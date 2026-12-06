import { useState } from "react";

import { ApiError, predictPrice } from "./api.js";
import { MODEL_SUGGESTIONS } from "./modelSuggestions.js";
import {
  BODY_TYPE_SUGGESTIONS,
  FUEL_SUGGESTIONS,
  MAKE_SUGGESTIONS,
  REGION_SUGGESTIONS,
  TRANSMISSION_SUGGESTIONS,
} from "./suggestions.js";
import {
  GEARBOX_OPTIONS,
  INITIAL_FORM,
  validateForm,
} from "./validation.js";

const MODEL_LOOKUP = new Map(
  Object.entries(MODEL_SUGGESTIONS).map(([make, models]) => [
    make.toLowerCase(),
    models,
  ])
);

function modelsForMake(make) {
  return MODEL_LOOKUP.get(String(make ?? "").trim().toLowerCase()) ?? [];
}

const COMPARISON_LABELS = {
  below_estimate: {
    label: "Poniżej prognozy",
    description: "Cena oferty jest niższa niż dolna granica przedziału.",
    tone: "below",
  },
  around_estimate: {
    label: "W granicach prognozy",
    description: "Cena oferty mieści się w przedziale prognozy.",
    tone: "around",
  },
  above_estimate: {
    label: "Powyżej prognozy",
    description: "Cena oferty jest wyższa niż górna granica przedziału.",
    tone: "above",
  },
};

const CONDITION_FIELDS = [
  { name: "damaged", label: "Uszkodzony" },
  { name: "no_accident", label: "Bezwypadkowy" },
  { name: "service_aso", label: "Serwisowany w ASO" },
  { name: "first_owner", label: "Pierwszy właściciel" },
  { name: "registered_pl", label: "Zarejestrowany w Polsce" },
  { name: "imported", label: "Importowany" },
];

const TRI_STATE_OPTIONS = [
  { value: "unknown", label: "Nie wiem" },
  { value: "yes", label: "Tak" },
  { value: "no", label: "Nie" },
];

const currency = new Intl.NumberFormat("pl-PL", {
  style: "currency",
  currency: "PLN",
  maximumFractionDigits: 0,
});

function money(value) {
  return currency.format(value);
}

function Field({ label, htmlFor, error, wide = false, children }) {
  return (
    <div className={`field${wide ? " field--wide" : ""}${error ? " field--error" : ""}`}>
      <label htmlFor={htmlFor}>{label}</label>
      {children}
      {error ? (
        <p className="field-error" id={`${htmlFor}-error`} role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

function TextInput({ id, name, value, onChange, error, ...props }) {
  return (
    <input
      id={id}
      name={name}
      value={value}
      onChange={onChange}
      aria-invalid={Boolean(error)}
      aria-describedby={error ? `${id}-error` : undefined}
      {...props}
    />
  );
}

function SelectInput({ id, name, value, onChange, error, options, emptyLabel = "Nie podano" }) {
  return (
    <select
      id={id}
      name={name}
      value={value}
      onChange={onChange}
      aria-invalid={Boolean(error)}
      aria-describedby={error ? `${id}-error` : undefined}
    >
      <option value="">{emptyLabel}</option>
      {options.map((option) => (
        <option key={option} value={option}>
          {option}
        </option>
      ))}
    </select>
  );
}

function clamp(value, minimum, maximum) {
  return Math.min(Math.max(value, minimum), maximum);
}

function RangeBar({ lower, upper, estimate, asking }) {
  const span = upper - lower || 1;
  const estimatePosition = clamp(((estimate - lower) / span) * 100, 2, 98);
  const askingPosition = clamp(((asking - lower) / span) * 100, 2, 98);

  return (
    <div className="range">
      <div
        className="range__track"
        aria-label={`Przedział prognozy od ${money(lower)} do ${money(upper)}. Prognoza ${money(
          estimate
        )}. Cena ofertowa ${money(asking)}.`}
      >
        <span className="range__interval" />
        <span className="range__estimate" style={{ left: `${estimatePosition}%` }} />
        <span className="range__offer" style={{ left: `${askingPosition}%` }}>
          <span className="range__offer-mark" />
        </span>
      </div>
      <div className="range__scale">
        <span>{money(lower)}</span>
        <span>{money(upper)}</span>
      </div>
      <div className="range__legend">
        <span>
          <i className="range__key range__key--model" aria-hidden="true" />
          Prognoza modelu
        </span>
        <span>
          <i className="range__key range__key--offer" aria-hidden="true" />
          Cena ofertowa
        </span>
      </div>
    </div>
  );
}

function ResultCard({ result }) {
  const comparison = COMPARISON_LABELS[result.comparison];
  return (
    <section className="result" aria-live="polite" aria-labelledby="result-title">
      <p className="eyebrow">Prognozowana cena</p>
      <p className="result__price" id="result-title">
        {money(result.estimated_price_pln)}
      </p>
      <p className="result__interval">
        Przedział: {money(result.prediction_interval_pln.lower)} –{" "}
        {money(result.prediction_interval_pln.upper)}
      </p>

      <RangeBar
        lower={result.prediction_interval_pln.lower}
        upper={result.prediction_interval_pln.upper}
        estimate={result.estimated_price_pln}
        asking={result.asking_price_pln}
      />

      <div className="result__offer">
        <div>
          <p className="eyebrow">Cena ofertowa</p>
          <p className="result__offer-price">{money(result.asking_price_pln)}</p>
        </div>
        <div className="result__verdict">
          <p className="result__verdict-label">{comparison.label}</p>
          <p className="result__description">{comparison.description}</p>
        </div>
      </div>
    </section>
  );
}

function ErrorPanel({ error }) {
  return (
    <div className="alert" role="alert">
      <strong>Nie udało się wykonać wyceny.</strong>
      <p>{error.message}</p>
      {error.status ? <p className="alert__code">Kod odpowiedzi: {error.status}</p> : null}
    </div>
  );
}

export default function App() {
  const [form, setForm] = useState(INITIAL_FORM);
  const [errors, setErrors] = useState({});
  const [result, setResult] = useState(null);
  const [requestError, setRequestError] = useState(null);
  const [loading, setLoading] = useState(false);

  function handleChange(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
    setErrors((current) => {
      if (!current[name]) return current;
      const next = { ...current };
      delete next[name];
      return next;
    });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setRequestError(null);
    setResult(null);

    const { errors: validationErrors, payload } = validateForm(form);
    setErrors(validationErrors);
    if (!payload) {
      return;
    }

    setLoading(true);
    try {
      const prediction = await predictPrice(payload);
      setResult(prediction);
    } catch (error) {
      setRequestError(
        error instanceof ApiError
          ? error
          : new ApiError("Wystąpił nieoczekiwany błąd. Spróbuj ponownie.")
      );
    } finally {
      setLoading(false);
    }
  }

  function handleReset() {
    setForm(INITIAL_FORM);
    setErrors({});
    setResult(null);
    setRequestError(null);
  }

  return (
    <div className="page">
      <header className="view-header">
        <h1>Wycena pojazdu</h1>
      </header>

      <main className="layout">
        <form className="form-panel" onSubmit={handleSubmit} noValidate>
          <fieldset>
            <legend>Dane podstawowe</legend>
            <div className="grid">
              <Field label="Marka" htmlFor="make" error={errors.make}>
                <TextInput
                  id="make"
                  name="make"
                  value={form.make}
                  onChange={handleChange}
                  error={errors.make}
                  placeholder="Toyota"
                  autoComplete="off"
                  list="make-suggestions"
                />
              </Field>
              <Field label="Model" htmlFor="model" error={errors.model}>
                <TextInput
                  id="model"
                  name="model"
                  value={form.model}
                  onChange={handleChange}
                  error={errors.model}
                  placeholder="Corolla"
                  autoComplete="off"
                  list="model-suggestions"
                />
              </Field>
              <Field label="Rok produkcji" htmlFor="year" error={errors.year}>
                <TextInput
                  id="year"
                  name="year"
                  type="number"
                  inputMode="numeric"
                  min="1950"
                  max="2027"
                  step="1"
                  value={form.year}
                  onChange={handleChange}
                  error={errors.year}
                  placeholder="2020"
                />
              </Field>
              <Field label="Przebieg (km)" htmlFor="mileage_km" error={errors.mileage_km}>
                <TextInput
                  id="mileage_km"
                  name="mileage_km"
                  type="number"
                  inputMode="numeric"
                  min="0"
                  max="2000000"
                  step="1"
                  value={form.mileage_km}
                  onChange={handleChange}
                  error={errors.mileage_km}
                  placeholder="65000"
                />
              </Field>
            </div>
          </fieldset>

          <fieldset>
            <legend>Dane techniczne</legend>
            <div className="grid">
              <Field label="Pojemność (cm³)" htmlFor="engine_cc" error={errors.engine_cc}>
                <TextInput
                  id="engine_cc"
                  name="engine_cc"
                  type="number"
                  inputMode="numeric"
                  min="500"
                  max="8000"
                  step="1"
                  value={form.engine_cc}
                  onChange={handleChange}
                  error={errors.engine_cc}
                  placeholder="1798"
                />
              </Field>
              <Field label="Moc (KM)" htmlFor="engine_power_km" error={errors.engine_power_km}>
                <TextInput
                  id="engine_power_km"
                  name="engine_power_km"
                  type="number"
                  inputMode="numeric"
                  min="20"
                  max="2000"
                  step="1"
                  value={form.engine_power_km}
                  onChange={handleChange}
                  error={errors.engine_power_km}
                  placeholder="122"
                />
              </Field>
              <Field label="Paliwo" htmlFor="fuel_type" error={errors.fuel_type}>
                <SelectInput
                  id="fuel_type"
                  name="fuel_type"
                  value={form.fuel_type}
                  onChange={handleChange}
                  error={errors.fuel_type}
                  options={FUEL_SUGGESTIONS}
                />
              </Field>
              <Field label="Skrzynia" htmlFor="gearbox" error={errors.gearbox}>
                <SelectInput
                  id="gearbox"
                  name="gearbox"
                  value={form.gearbox}
                  onChange={handleChange}
                  error={errors.gearbox}
                  options={GEARBOX_OPTIONS}
                />
              </Field>
              <Field label="Napęd" htmlFor="transmission" error={errors.transmission}>
                <SelectInput
                  id="transmission"
                  name="transmission"
                  value={form.transmission}
                  onChange={handleChange}
                  error={errors.transmission}
                  options={TRANSMISSION_SUGGESTIONS}
                />
              </Field>
              <Field label="Nadwozie" htmlFor="body_type" error={errors.body_type}>
                <SelectInput
                  id="body_type"
                  name="body_type"
                  value={form.body_type}
                  onChange={handleChange}
                  error={errors.body_type}
                  options={BODY_TYPE_SUGGESTIONS}
                />
              </Field>
              <Field label="Województwo" htmlFor="region" error={errors.region} wide>
                <SelectInput
                  id="region"
                  name="region"
                  value={form.region}
                  onChange={handleChange}
                  error={errors.region}
                  options={REGION_SUGGESTIONS}
                />
              </Field>
            </div>
          </fieldset>

          <fieldset>
            <legend>Stan i historia</legend>
            <div className="grid">
              {CONDITION_FIELDS.map((field) => (
                <Field
                  key={field.name}
                  label={field.label}
                  htmlFor={field.name}
                  error={errors[field.name]}
                >
                  <select
                    id={field.name}
                    name={field.name}
                    value={form[field.name]}
                    onChange={handleChange}
                    aria-invalid={Boolean(errors[field.name])}
                    aria-describedby={
                      errors[field.name] ? `${field.name}-error` : undefined
                    }
                  >
                    {TRI_STATE_OPTIONS.map((option) => (
                      <option key={option.value} value={option.value}>
                        {option.label}
                      </option>
                    ))}
                  </select>
                </Field>
              ))}
            </div>
          </fieldset>

          <fieldset>
            <legend>Oferta</legend>
            <div className="grid">
              <Field
                label="Cena ofertowa (PLN)"
                htmlFor="asking_price_pln"
                error={errors.asking_price_pln}
                wide
              >
                <TextInput
                  id="asking_price_pln"
                  name="asking_price_pln"
                  type="number"
                  inputMode="decimal"
                  min="1000"
                  max="5000000"
                  step="100"
                  value={form.asking_price_pln}
                  onChange={handleChange}
                  error={errors.asking_price_pln}
                  placeholder="64000"
                />
              </Field>
            </div>
          </fieldset>

          <div className="actions">
            <button className="button button--primary" type="submit" disabled={loading}>
              {loading ? "Obliczanie…" : "Wyceń"}
            </button>
            <button
              className="button button--ghost"
              type="button"
              onClick={handleReset}
              disabled={loading}
            >
              Wyczyść
            </button>
          </div>

          <datalist id="make-suggestions">
            {MAKE_SUGGESTIONS.map((option) => (
              <option key={option} value={option} />
            ))}
          </datalist>
          <datalist id="model-suggestions">
            {modelsForMake(form.make).map((option) => (
              <option key={option} value={option} />
            ))}
          </datalist>
        </form>

        <aside className="result-panel" aria-live="polite">
          {requestError ? <ErrorPanel error={requestError} /> : null}
          {result ? <ResultCard result={result} /> : null}
          {!result && !requestError ? (
            <div className="placeholder">
              <h2>Brak wyniku</h2>
              <p>Wypełnij formularz, aby zobaczyć wycenę.</p>
            </div>
          ) : null}
          {loading ? (
            <div className="loading" role="status">
              <span className="spinner" aria-hidden="true" />
              Obliczanie…
            </div>
          ) : null}
        </aside>
      </main>

      <footer className="footer">
      </footer>
    </div>
  );
}
