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

const currency = new Intl.NumberFormat("pl-PL", {
  style: "currency",
  currency: "PLN",
  maximumFractionDigits: 0,
});

function money(value) {
  return currency.format(value);
}

function Field({ label, htmlFor, error, hint, children }) {
  return (
    <div className={`field${error ? " field--error" : ""}`}>
      <label htmlFor={htmlFor}>{label}</label>
      {children}
      {hint && !error ? <p className="hint">{hint}</p> : null}
      {error ? (
        <p className="field-error" id={`${htmlFor}-error`} role="alert">
          {error}
        </p>
      ) : null}
    </div>
  );
}

function SuggestionChips({ options, value, onSelect, label = "Podpowiedzi" }) {
  const [expanded, setExpanded] = useState(false);
  const filtered = options.filter((option) => option !== value);
  if (filtered.length === 0) return null;

  const visible = expanded ? filtered : filtered.slice(0, 8);
  return (
    <div className="suggestions">
      <span className="suggestions__label">{label}:</span>
      <div className="suggestions__items">
        {visible.map((option) => (
          <button
            key={option}
            className="chip"
            type="button"
            onClick={() => onSelect(option)}
          >
            {option}
          </button>
        ))}
        {filtered.length > 8 ? (
          <button
            className="chip chip--more"
            type="button"
            onClick={() => setExpanded((current) => !current)}
          >
            {expanded ? "mniej" : `+${filtered.length - 8} więcej`}
          </button>
        ) : null}
      </div>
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

const TRI_STATE_OPTIONS = [
  { value: "unknown", label: "Nie wiem" },
  { value: "yes", label: "Tak" },
  { value: "no", label: "Nie" },
];

function TriStateField({ name, label, value, onChange, hint }) {
  return (
    <fieldset className="tri-state">
      <legend>{label}</legend>
      <div className="tri-state__options">
        {TRI_STATE_OPTIONS.map((option) => (
          <label
            key={option.value}
            className={`tri-state__option${
              value === option.value ? " tri-state__option--selected" : ""
            }`}
          >
            <input
              type="radio"
              name={name}
              value={option.value}
              checked={value === option.value}
              onChange={onChange}
            />
            <span>{option.label}</span>
          </label>
        ))}
      </div>
      {hint ? <p className="hint">{hint}</p> : null}
    </fieldset>
  );
}

function ResultCard({ result }) {
  const comparison = COMPARISON_LABELS[result.comparison];
  return (
    <section className="result" aria-live="polite" aria-labelledby="result-title">
      <div className="result__top">
        <div>
          <p className="eyebrow">Prognozowana cena rynkowa</p>
          <p className="result__price" id="result-title">
            {money(result.estimated_price_pln)}
          </p>
          <p className="result__interval">
            Przedział: {money(result.prediction_interval_pln.lower)} –{" "}
            {money(result.prediction_interval_pln.upper)}
          </p>
        </div>
        <span className={`badge badge--${comparison.tone}`}>{comparison.label}</span>
      </div>

      <div className="result__offer">
        <div>
          <p className="eyebrow">Cena ofertowa</p>
          <p className="result__offer-price">{money(result.asking_price_pln)}</p>
        </div>
        <p className="result__description">{comparison.description}</p>
      </div>

      <dl className="result__meta">
        <div>
          <dt>Metoda</dt>
          <dd>{result.method}</dd>
        </div>
        <div>
          <dt>Wersja modelu</dt>
          <dd>{result.model_version}</dd>
        </div>
        <div>
          <dt>Wersja danych</dt>
          <dd>{result.data_version}</dd>
        </div>
      </dl>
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

  function selectSuggestion(name, value) {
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
      <header className="hero">
        <p className="eyebrow">Marabuty · projekt informatyczny</p>
        <h1>Ile naprawdę jest warte to auto?</h1>
        <p className="hero__lead">
          Wpisz parametry używanego samochodu i cenę z ogłoszenia. Otrzymasz
          orientacyjną cenę rynkową, przedział niepewności oraz ocenę, czy oferta
          jest poniżej, w granicach czy powyżej prognozy.
        </p>
      </header>

      <main className="layout">
        <form className="card form" onSubmit={handleSubmit} noValidate>
          <div className="card__heading">
            <div>
              <h2>Dane pojazdu</h2>
              <p>Wycena dotyczy wyłącznie samochodów używanych.</p>
            </div>
            <span className="pill">UC-01</span>
          </div>

          <fieldset>
            <legend>Podstawowe informacje</legend>
            <div className="grid">
              <Field
                label="Marka"
                htmlFor="make"
                error={errors.make}
                hint="Zacznij pisać lub wybierz z listy, np. Toyota."
              >
                <TextInput
                  id="make"
                  name="make"
                  value={form.make}
                  onChange={handleChange}
                  error={errors.make}
                  placeholder="np. Toyota"
                  autoComplete="off"
                  list="make-suggestions"
                />
                <SuggestionChips
                  options={MAKE_SUGGESTIONS}
                  value={form.make}
                  onSelect={(value) => selectSuggestion("make", value)}
                  label="Popularne marki"
                />
              </Field>
              <Field
                label="Model"
                htmlFor="model"
                error={errors.model}
                hint="Nazwa modelu z ogłoszenia, np. Corolla. Wersję możesz pominąć."
              >
                <TextInput
                  id="model"
                  name="model"
                  value={form.model}
                  onChange={handleChange}
                  error={errors.model}
                  placeholder="np. Corolla"
                  autoComplete="off"
                  list="model-suggestions"
                />
                <SuggestionChips
                  options={modelsForMake(form.make)}
                  value={form.model}
                  onSelect={(value) => selectSuggestion("model", value)}
                  label="Popularne modele"
                />
              </Field>
              <Field
                label="Rok produkcji"
                htmlFor="year"
                error={errors.year}
                hint="1950–2027"
              >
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
              <Field
                label="Przebieg (km)"
                htmlFor="mileage_km"
                error={errors.mileage_km}
                hint="0–2 000 000 km"
              >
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
            <legend>Dane techniczne <span>(opcjonalne)</span></legend>
            <p className="section-note">
              Nie znasz wartości? Zostaw pole puste — model uzupełni brak na
              podstawie pozostałych danych. Każde dodatkowe pole poprawia
              dokładność wyceny.
            </p>
            <div className="grid">
              <Field
                label="Pojemność silnika (cm³)"
                htmlFor="engine_cc"
                error={errors.engine_cc}
                hint="Z dowodu rejestracyjnego, 500–8 000."
              >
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
              <Field
                label="Moc silnika (KM)"
                htmlFor="engine_power_km"
                error={errors.engine_power_km}
                hint="W koniach mechanicznych, 20–2 000."
              >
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
              <Field
                label="Rodzaj paliwa"
                htmlFor="fuel_type"
                error={errors.fuel_type}
                hint="Wybierz z listy lub wpisz własną nazwę."
              >
                <TextInput
                  id="fuel_type"
                  name="fuel_type"
                  value={form.fuel_type}
                  onChange={handleChange}
                  error={errors.fuel_type}
                  placeholder="np. Benzyna"
                  autoComplete="off"
                  list="fuel-suggestions"
                />
                <SuggestionChips
                  options={FUEL_SUGGESTIONS}
                  value={form.fuel_type}
                  onSelect={(value) => selectSuggestion("fuel_type", value)}
                  label="Najczęstsze paliwa"
                />
              </Field>
              <Field
                label="Skrzynia biegów"
                htmlFor="gearbox"
                error={errors.gearbox}
                hint="Jeśli nie wiesz, pozostaw „Nie podano”."
              >
                <select
                  id="gearbox"
                  name="gearbox"
                  value={form.gearbox}
                  onChange={handleChange}
                  aria-invalid={Boolean(errors.gearbox)}
                  aria-describedby={errors.gearbox ? "gearbox-error" : undefined}
                >
                  <option value="">Nie podano</option>
                  {GEARBOX_OPTIONS.map((option) => (
                    <option key={option} value={option}>
                      {option}
                    </option>
                  ))}
                </select>
              </Field>
              <Field
                label="Napęd"
                htmlFor="transmission"
                error={errors.transmission}
                hint="np. Na przednie koła albo 4x4 (stały)."
              >
                <TextInput
                  id="transmission"
                  name="transmission"
                  value={form.transmission}
                  onChange={handleChange}
                  error={errors.transmission}
                  placeholder="np. Na przednie koła"
                  autoComplete="off"
                  list="transmission-suggestions"
                />
                <SuggestionChips
                  options={TRANSMISSION_SUGGESTIONS}
                  value={form.transmission}
                  onSelect={(value) => selectSuggestion("transmission", value)}
                  label="Rodzaje napędu"
                />
              </Field>
              <Field
                label="Typ nadwozia"
                htmlFor="body_type"
                error={errors.body_type}
                hint="np. Hatchback, Kombi, SUV."
              >
                <TextInput
                  id="body_type"
                  name="body_type"
                  value={form.body_type}
                  onChange={handleChange}
                  error={errors.body_type}
                  placeholder="np. Hatchback"
                  autoComplete="off"
                  list="body-type-suggestions"
                />
                <SuggestionChips
                  options={BODY_TYPE_SUGGESTIONS}
                  value={form.body_type}
                  onSelect={(value) => selectSuggestion("body_type", value)}
                  label="Typy nadwozia"
                />
              </Field>
              <Field
                label="Województwo"
                htmlFor="region"
                error={errors.region}
                hint="Region z ogłoszenia; lista zawiera polskie województwa."
              >
                <TextInput
                  id="region"
                  name="region"
                  value={form.region}
                  onChange={handleChange}
                  error={errors.region}
                  placeholder="np. Mazowieckie"
                  autoComplete="off"
                  list="region-suggestions"
                />
                <SuggestionChips
                  options={REGION_SUGGESTIONS}
                  value={form.region}
                  onSelect={(value) => selectSuggestion("region", value)}
                  label="Województwa"
                />
              </Field>
            </div>
          </fieldset>

          <fieldset>
            <legend>
              Stan i historia <span>(opcjonalne)</span>
            </legend>
            <p className="section-note">
              Nie wiesz? Zostaw „Nie wiem” — model nie zakłada wtedy żadnej z
              tych cech. Odpowiedzi „Tak” i „Nie” dotyczą deklaracji z ogłoszenia.
            </p>
            <div className="grid grid--tri-state">
              <TriStateField
                name="damaged"
                label="Uszkodzony"
                value={form.damaged}
                onChange={handleChange}
              />
              <TriStateField
                name="no_accident"
                label="Bezwypadkowy"
                value={form.no_accident}
                onChange={handleChange}
              />
              <TriStateField
                name="service_aso"
                label="Serwisowany w ASO"
                value={form.service_aso}
                onChange={handleChange}
              />
              <TriStateField
                name="first_owner"
                label="Pierwszy właściciel"
                value={form.first_owner}
                onChange={handleChange}
              />
              <TriStateField
                name="registered_pl"
                label="Zarejestrowany w Polsce"
                value={form.registered_pl}
                onChange={handleChange}
              />
              <TriStateField
                name="imported"
                label="Importowany"
                value={form.imported}
                onChange={handleChange}
              />
            </div>
          </fieldset>

          <fieldset>
            <legend>Oferta</legend>
            <div className="grid">
              <Field
                label="Cena ofertowa (PLN)"
                htmlFor="asking_price_pln"
                error={errors.asking_price_pln}
                hint="Cena z ogłoszenia, 1 000–5 000 000 PLN."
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
              {loading ? "Obliczam…" : "Wyceń samochód"}
            </button>
            <button
              className="button button--ghost"
              type="button"
              onClick={handleReset}
              disabled={loading}
            >
              Wyczyść formularz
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
          <datalist id="fuel-suggestions">
            {FUEL_SUGGESTIONS.map((option) => (
              <option key={option} value={option} />
            ))}
          </datalist>
          <datalist id="transmission-suggestions">
            {TRANSMISSION_SUGGESTIONS.map((option) => (
              <option key={option} value={option} />
            ))}
          </datalist>
          <datalist id="body-type-suggestions">
            {BODY_TYPE_SUGGESTIONS.map((option) => (
              <option key={option} value={option} />
            ))}
          </datalist>
          <datalist id="region-suggestions">
            {REGION_SUGGESTIONS.map((option) => (
              <option key={option} value={option} />
            ))}
          </datalist>
        </form>

        <aside className="side" aria-live="polite">
          {requestError ? <ErrorPanel error={requestError} /> : null}
          {result ? <ResultCard result={result} /> : null}
          {!result && !requestError ? (
            <div className="placeholder">
              <p className="eyebrow">Wynik wyceny</p>
              <h2>Tu pojawi się prognoza</h2>
              <p>
                Wypełnij formularz i dodaj cenę ofertową. Model zwróci cenę w PLN,
                przedział niepewności i ocenę oferty. Aplikacja nie zapisuje historii
                wycen ani danych osobowych.
              </p>
            </div>
          ) : null}
          {loading ? (
            <div className="loading" role="status">
              <span className="spinner" aria-hidden="true" />
              Trwa obliczanie wyceny…
            </div>
          ) : null}
        </aside>
      </main>

      <footer className="footer">
        <p>
          Prognoza dotyczy cen ofertowych z jednej migawki rynku i nie jest wyceną
          transakcyjną ani poradą inwestycyjną.
        </p>
      </footer>
    </div>
  );
}
