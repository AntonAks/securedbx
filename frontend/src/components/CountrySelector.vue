<template>
  <div class="mb-6">
    <label class="block text-gray-700 dark:text-slate-300 font-medium mb-3">{{ $t('components.geo.label') }}</label>
    <label class="flex items-center cursor-pointer">
      <input type="checkbox" v-model="enabled" class="mr-2 text-blue-600 focus:ring-blue-500">
      <span class="text-gray-700 dark:text-slate-300">{{ $t('components.geo.enable') }}</span>
    </label>

    <div v-if="enabled" class="mt-3 p-3 bg-gray-100 dark:bg-slate-800 rounded-lg border border-gray-200 dark:border-slate-700">
      <div v-if="selected.length" class="flex flex-wrap gap-2 mb-3">
        <span
          v-for="code in selected"
          :key="code"
          class="inline-flex items-center gap-1 px-2 py-1 bg-blue-100 dark:bg-blue-900 text-blue-800 dark:text-blue-200 rounded text-sm"
        >
          {{ nameOf(code) }}
          <button
            type="button"
            class="font-bold"
            :aria-label="$t('components.geo.remove', { country: nameOf(code) })"
            @click="remove(code)"
          >×</button>
        </span>
      </div>

      <select
        v-model="pick"
        :aria-label="$t('components.geo.addCountry')"
        :disabled="selected.length >= MAX_COUNTRIES"
        class="w-full px-3 py-2 bg-white dark:bg-slate-900 border border-gray-300 dark:border-slate-600 rounded text-gray-900 dark:text-slate-200 focus:outline-none focus:border-blue-500"
      >
        <option value="">{{ $t('components.geo.addCountry') }}</option>
        <option v-for="country in available" :key="country.code" :value="country.code">{{ country.name }}</option>
      </select>

      <p v-if="selected.length" class="text-gray-700 dark:text-slate-300 text-sm mt-3">{{ $t('components.geo.rule') }}</p>
      <p v-else class="text-amber-600 dark:text-amber-400 text-sm mt-3">{{ $t('components.geo.pickAtLeastOne') }}</p>

      <p class="text-gray-500 dark:text-slate-400 text-sm mt-3">{{ $t('components.geo.shareSeparately') }}</p>
      <p class="text-gray-500 dark:text-slate-400 text-sm mt-1">{{ $t('components.geo.notCrypto') }}</p>
      <p v-if="selected.length >= MAX_COUNTRIES" class="text-amber-600 dark:text-amber-400 text-sm mt-1">
        {{ $t('components.geo.maxReached', { max: MAX_COUNTRIES }) }}
      </p>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { listCountries } from '../lib/countries.js';

// Mirrors MAX_ALLOWED_COUNTRIES in backend/shared/constants.py
const MAX_COUNTRIES = 10;

const props = defineProps({
  modelValue: { type: Array, default: () => [] },
});
const emit = defineEmits(['update:modelValue']);

const { locale } = useI18n();
const enabled = ref(props.modelValue.length > 0);
const selected = ref([...props.modelValue]);
const pick = ref('');

const countries = computed(() => listCountries(locale.value));
const available = computed(() => countries.value.filter((c) => !selected.value.includes(c.code)));

function nameOf(code) {
  return countries.value.find((c) => c.code === code)?.name ?? code;
}

function remove(code) {
  selected.value = selected.value.filter((c) => c !== code);
}

watch(pick, (code) => {
  if (code && selected.value.length < MAX_COUNTRIES) selected.value = [...selected.value, code];
  pick.value = '';
});

watch(enabled, (on) => {
  if (!on) selected.value = [];
});

watch(selected, (codes) => emit('update:modelValue', codes), { deep: true });
</script>
