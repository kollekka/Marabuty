import { FIELD_LABELS } from "./validation.js";

export class ApiError extends Error {
  constructor(message, { status = null, error = null, details = null } = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.error = error;
    this.details = details;
  }
}

function fieldLabel(field) {
  return FIELD_LABELS[field] ?? field;
}

function validationDetails(detail) {
  if (!Array.isArray(detail)) {
    return typeof detail === "string" ? detail : "Niepoprawne dane pojazdu.";
  }
  return detail
    .map((item) => {
      if (!item || typeof item !== "object") return String(item);
      const field = fieldLabel(item.field ?? "");
      return field ? `${field}: ${item.message ?? "niepoprawna wartość"}` : item.message;
    })
    .join(" ");
}

async function readJson(response) {
  try {
    return await response.json();
  } catch {
    return null;
  }
}

function assertValidPrediction(data) {
  const estimate = data?.estimated_price_pln;
  const lower = data?.prediction_interval_pln?.lower;
  const upper = data?.prediction_interval_pln?.upper;

  if (
    !Number.isFinite(estimate) ||
    !Number.isFinite(lower) ||
    !Number.isFinite(upper) ||
    lower <= 0 ||
    estimate <= 0 ||
    upper <= 0 ||
    lower > estimate ||
    estimate > upper ||
    !["below_estimate", "around_estimate", "above_estimate"].includes(data?.comparison)
  ) {
    throw new ApiError("API zwróciło odpowiedź niezgodną z kontraktem wyceny.");
  }
  return data;
}

/**
 * Wysyła żądanie do POST /predict i zamienia odpowiedzi błędów API na
 * komunikaty zrozumiałe dla użytkownika. Funkcja nigdy nie zwraca ceny
 * zastępczej ani wartości 0.
 */
export async function predictPrice(
  payload,
  { fetchImpl = globalThis.fetch, baseUrl = import.meta.env.VITE_API_BASE_URL ?? "" } = {}
) {
  const apiBase = String(baseUrl).replace(/\/+$/, "");
  let response;
  try {
    response = await fetchImpl(`${apiBase}/predict`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  } catch {
    throw new ApiError(
      "Nie można połączyć się z API wyceny. Sprawdź, czy backend działa na porcie 8000."
    );
  }

  const data = await readJson(response);

  if (!response.ok) {
    if (response.status === 400 && data?.error === "invalid_json") {
      throw new ApiError("Treść żądania nie jest poprawnym JSON-em.", {
        status: 400,
        error: data.error,
      });
    }
    if (response.status === 422) {
      throw new ApiError(validationDetails(data?.detail), {
        status: 422,
        error: data?.error ?? "invalid_vehicle_input",
        details: data?.detail,
      });
    }
    if (response.status === 503) {
      throw new ApiError(
        "Model wyceny nie jest jeszcze dostępny. Spróbuj ponownie po wytrenowaniu artefaktu.",
        { status: 503, error: data?.error ?? "model_not_ready" }
      );
    }
    if (response.status === 500) {
      throw new ApiError(
        "Nie udało się obliczyć wyceny. Spróbuj ponownie lub popraw dane pojazdu.",
        { status: 500, error: data?.error ?? "prediction_failed" }
      );
    }
    throw new ApiError(
      typeof data?.detail === "string"
        ? data.detail
        : `API zwróciło błąd HTTP ${response.status}.`,
      { status: response.status, error: data?.error ?? null }
    );
  }

  return assertValidPrediction(data);
}
