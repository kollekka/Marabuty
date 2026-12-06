export const FIELD_LABELS = {
  make: "Marka",
  model: "Model",
  year: "Rok produkcji",
  mileage_km: "Przebieg (km)",
  engine_cc: "Pojemność silnika (cm³)",
  engine_power_km: "Moc silnika (KM)",
  fuel_type: "Rodzaj paliwa",
  gearbox: "Skrzynia biegów",
  transmission: "Napęd",
  body_type: "Typ nadwozia",
  region: "Województwo",
  damaged: "Uszkodzony",
  registered_pl: "Zarejestrowany w Polsce",
  first_owner: "Pierwszy właściciel",
  no_accident: "Bezwypadkowy",
  service_aso: "Serwisowany w ASO",
  imported: "Importowany",
  asking_price_pln: "Cena ofertowa (PLN)",
};

export const TRI_STATE_FIELDS = [
  "damaged",
  "no_accident",
  "service_aso",
  "first_owner",
  "registered_pl",
  "imported",
];

export const INITIAL_FORM = {
  make: "",
  model: "",
  year: "",
  mileage_km: "",
  engine_cc: "",
  engine_power_km: "",
  fuel_type: "",
  gearbox: "",
  transmission: "",
  body_type: "",
  region: "",
  damaged: "unknown",
  no_accident: "unknown",
  service_aso: "unknown",
  first_owner: "unknown",
  registered_pl: "unknown",
  imported: "unknown",
  asking_price_pln: "",
};

const TEXT_FIELDS = ["make", "model"];
const OPTIONAL_TEXT_FIELDS = [
  "fuel_type",
  "transmission",
  "body_type",
  "region",
];

export const GEARBOX_OPTIONS = ["Manualna", "Automatyczna"];

function empty(value) {
  return value === undefined || value === null || String(value).trim() === "";
}

function integerInRange(value, minimum, maximum) {
  if (empty(value)) {
    return { error: "To pole jest wymagane." };
  }
  const number = Number(value);
  if (!Number.isFinite(number)) {
    return { error: "Wpisz liczbę." };
  }
  if (!Number.isInteger(number)) {
    return { error: "Wpisz liczbę całkowitą." };
  }
  if (number < minimum || number > maximum) {
    const lower = minimum.toLocaleString("pl-PL");
    const upper = maximum.toLocaleString("pl-PL");
    return { error: `Wartość musi mieścić się w zakresie ${lower}–${upper}.` };
  }
  return { value: number };
}

function optionalIntegerInRange(value, minimum, maximum) {
  if (empty(value)) {
    return { value: null };
  }
  return integerInRange(value, minimum, maximum);
}

export function validateForm(values) {
  const errors = {};
  const payload = {};

  for (const field of TEXT_FIELDS) {
    const text = String(values[field] ?? "").trim();
    if (!text) {
      errors[field] = "To pole jest wymagane.";
    } else if (text.length > 100) {
      errors[field] = "Maksymalnie 100 znaków.";
    } else {
      payload[field] = text;
    }
  }

  const year = integerInRange(values.year, 1950, 2027);
  if (year.error) errors.year = year.error;
  else payload.year = year.value;

  const mileage = integerInRange(values.mileage_km, 0, 2_000_000);
  if (mileage.error) errors.mileage_km = mileage.error;
  else payload.mileage_km = mileage.value;

  const engineCc = optionalIntegerInRange(values.engine_cc, 500, 8_000);
  if (engineCc.error) errors.engine_cc = engineCc.error;
  else payload.engine_cc = engineCc.value;

  const power = optionalIntegerInRange(values.engine_power_km, 20, 2_000);
  if (power.error) errors.engine_power_km = power.error;
  else payload.engine_power_km = power.value;

  for (const field of OPTIONAL_TEXT_FIELDS) {
    const text = String(values[field] ?? "").trim();
    if (text.length > 100) {
      errors[field] = "Maksymalnie 100 znaków.";
    } else {
      payload[field] = text || null;
    }
  }

  const gearbox = String(values.gearbox ?? "").trim();
  if (gearbox && !GEARBOX_OPTIONS.includes(gearbox)) {
    errors.gearbox = "Wybierz wartość z listy.";
  } else {
    payload.gearbox = gearbox || null;
  }

  for (const field of TRI_STATE_FIELDS) {
    const value = String(values[field] ?? "unknown");
    if (value === "yes") {
      payload[field] = true;
    } else if (value === "no") {
      payload[field] = false;
    } else {
      payload[field] = null;
    }
  }

  if (empty(values.asking_price_pln)) {
    errors.asking_price_pln = "To pole jest wymagane.";
  } else {
    const price = Number(values.asking_price_pln);
    if (!Number.isFinite(price)) {
      errors.asking_price_pln = "Wpisz liczbę.";
    } else if (price < 1_000 || price > 5_000_000) {
      errors.asking_price_pln = "Cena ofertowa musi mieścić się w zakresie 1 000–5 000 000 PLN.";
    } else {
      payload.asking_price_pln = price;
    }
  }

  return {
    errors,
    payload: Object.keys(errors).length === 0 ? payload : null,
  };
}
