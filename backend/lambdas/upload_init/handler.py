"""Lambda function: Initialize file upload."""

import logging
import os
import time
from typing import Any

from shared.constants import (
    ACCESS_MODE_MULTI,
    ACCESS_MODE_ONE_TIME,
    TTL_TO_SECONDS,
    UPLOAD_URL_EXPIRY_SECONDS,
)
from shared.dynamo import create_file_record, generate_unique_file_id
from shared.exceptions import ValidationError
from shared.request_helpers import get_source_ip, parse_json_body
from shared.response import error_response, success_response
from shared.s3 import generate_upload_url
from shared.security import hash_ip_secure, require_cloudfront_and_auth
from shared.validation import (
    validate_access_mode,
    validate_allowed_countries,
    validate_encrypted_key,
    validate_file_size,
    validate_salt,
    validate_ttl,
)

logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Environment variables
BUCKET_NAME = os.environ.get("BUCKET_NAME")
TABLE_NAME = os.environ.get("TABLE_NAME")


def ttl_to_seconds(ttl) -> int:
    """
    Convert TTL value to seconds.

    Args:
        ttl: Either a preset string ("1h", "12h", "24h") or minutes (int/float)

    Returns:
        TTL in seconds
    """
    if isinstance(ttl, str) and ttl in TTL_TO_SECONDS:
        return TTL_TO_SECONDS[ttl]

    # Numeric TTL is in minutes, convert to seconds
    return int(ttl) * 60


@require_cloudfront_and_auth
def handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """
    Initialize file or text secret upload.

    Security verification (CloudFront origin + reCAPTCHA) is handled by decorator.

    Expected request body (file):
    {
        "content_type": "file",
        "file_size": 1024,
        "ttl": "1h",
        "recaptcha_token": "token",
        "allowed_countries": ["UA", "PL"]  // optional, any mode; opens only from these
    }

    Expected request body (text):
    {
        "content_type": "text",
        "encrypted_text": "base64-encrypted-text",
        "ttl": "1h",
        "recaptcha_token": "token",
        "text_size": 42  // optional; original byte count before encryption
    }

    Expected request body (vault file):
    {
        "content_type": "file",
        "file_size": 1024,
        "ttl": "1h",
        "access_mode": "multi",
        "salt": "base64-salt",
        "encrypted_key": "base64-encrypted-key",
        "recaptcha_token": "token"
    }

    Expected request body (vault text):
    {
        "content_type": "text",
        "encrypted_text": "base64-encrypted-text",
        "ttl": "1h",
        "access_mode": "multi",
        "salt": "base64-salt",
        "encrypted_key": "base64-encrypted-key",
        "recaptcha_token": "token",
        "text_size": 42  // optional; original byte count before encryption
    }

    Returns:
    {
        "file_id": "uuid",
        "upload_url": "presigned-s3-url",  // Only for files
        "expires_at": 1234567890
    }
    """
    try:
        # Parse request body
        body = parse_json_body(event)
        content_type = body.get("content_type", "file")
        ttl = body.get("ttl")
        access_mode = body.get("access_mode", ACCESS_MODE_ONE_TIME)

        # Validate TTL and access mode
        validate_ttl(ttl)
        validate_access_mode(access_mode)
        allowed_countries = validate_allowed_countries(body.get("allowed_countries"))

        salt = None
        encrypted_key = None
        raw_salt = body.get("salt")
        raw_encrypted_key = body.get("encrypted_key")
        if raw_salt or raw_encrypted_key:
            validate_salt(raw_salt)
            validate_encrypted_key(raw_encrypted_key)
            salt = raw_salt
            encrypted_key = raw_encrypted_key

        # Calculate expiration timestamp
        ttl_seconds = ttl_to_seconds(ttl)
        expires_at = int(time.time()) + ttl_seconds

        # Hash IP address (privacy)
        source_ip = get_source_ip(event)
        ip_hash = hash_ip_secure(source_ip)

        # Generate a unique short file ID
        file_id = generate_unique_file_id(TABLE_NAME)

        # Handle based on content type
        if content_type == "text":
            encrypted_text = body.get("encrypted_text")
            if not encrypted_text:
                raise ValidationError("encrypted_text is required for text secrets")

            max_text_size = 100000 if access_mode == ACCESS_MODE_MULTI else 10000
            if len(encrypted_text) > max_text_size:
                raise ValidationError("Text secret too large")

            # Resolve file_size: prefer client-supplied original byte count
            raw_text_size = body.get("text_size")
            if raw_text_size is None:
                file_size = len(encrypted_text)  # backwards compat fallback
            else:
                # Validate: must be plain int (not bool, not float, not str)
                if type(raw_text_size) is not int:
                    raise ValidationError("text_size must be an integer")
                if raw_text_size <= 0:
                    raise ValidationError("text_size must be positive")
                if raw_text_size > len(encrypted_text):
                    raise ValidationError("text_size cannot exceed encrypted text length")
                file_size = raw_text_size

            create_file_record(
                table_name=TABLE_NAME,
                file_id=file_id,
                file_size=file_size,
                expires_at=expires_at,
                ip_hash=ip_hash,
                content_type="text",
                encrypted_text=encrypted_text,
                access_mode=access_mode,
                salt=salt,
                encrypted_key=encrypted_key,
                allowed_countries=allowed_countries,
            )

            logger.info(
                f"Text secret created: file_id={file_id}, size={file_size}, ttl={ttl}, access_mode={access_mode}"
            )

            return success_response(
                {
                    "file_id": file_id,
                    "expires_at": expires_at,
                }
            )

        else:
            file_size = body.get("file_size")
            validate_file_size(file_size)

            s3_key = f"files/{file_id}"

            create_file_record(
                table_name=TABLE_NAME,
                file_id=file_id,
                file_size=file_size,
                expires_at=expires_at,
                ip_hash=ip_hash,
                content_type="file",
                s3_key=s3_key,
                access_mode=access_mode,
                salt=salt,
                encrypted_key=encrypted_key,
                allowed_countries=allowed_countries,
            )

            upload_url = generate_upload_url(
                bucket_name=BUCKET_NAME,
                s3_key=s3_key,
                expires_in=UPLOAD_URL_EXPIRY_SECONDS,
            )

            logger.info(
                f"File upload initialized: file_id={file_id}, size={file_size}, ttl={ttl}, access_mode={access_mode}"
            )

            return success_response(
                {
                    "file_id": file_id,
                    "upload_url": upload_url,
                    "expires_at": expires_at,
                }
            )

    except ValidationError as e:
        logger.warning(f"Validation error: {e}")
        return error_response(str(e), 400)

    except RuntimeError as e:
        logger.error(str(e))
        return error_response("Failed to generate unique file ID. Please try again.", 500)

    except Exception:
        logger.exception("Unexpected error in upload_init")
        return error_response("Internal server error", 500)
