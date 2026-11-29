import { describe, expect, it, vi } from "vitest";

import { ApiError, predictPrice } from "./api.js";

function response(status, body) {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  };
}

const PAYLOAD = {
  make: "Toyota",
  model: "Corolla",
  year: 2020,
  mileage_km: 65000,
  asking_price_pln: 64000,
};

const VALID_RESPONSE = {
  estimated_price_pln: 62500,
  prediction_interval_pln: { lower: 57000, upper: 69000 },
  asking_price_pln: 64000,
  comparison: "around_estimate",
  currency: "PLN",
  method: "ridge_log_linear",
  model_version: "ridge-used-2026-11-01",
  data_version: "otomoto-2026-11-01",
};

describe("predictPrice", () => {
  it("zwraca poprawną odpowiedź API", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(response(200, VALID_RESPONSE));

    const result = await predictPrice(PAYLOAD, { fetchImpl, baseUrl: "http://api" });

    expect(result).toEqual(VALID_RESPONSE);
    expect(fetchImpl).toHaveBeenCalledWith(
      "http://api/predict",
      expect.objectContaining({ method: "POST" })
    );
  });

  it("zamienia 422 na czytelny błąd pola", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      response(422, {
        error: "invalid_vehicle_input",
        detail: [{ field: "year", message: "Input should be greater than 1949" }],
      })
    );

    await expect(predictPrice(PAYLOAD, { fetchImpl })).rejects.toMatchObject({
      name: "ApiError",
      status: 422,
      message: expect.stringContaining("Rok produkcji"),
    });
  });

  it("pokazuje 503 jako brak modelu, a nie cenę", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      response(503, { error: "model_not_ready", detail: "brak modelu" })
    );

    await expect(predictPrice(PAYLOAD, { fetchImpl })).rejects.toMatchObject({
      status: 503,
      message: expect.stringContaining("Model wyceny nie jest jeszcze dostępny"),
    });
  });

  it("odrzuca odpowiedź 200 niezgodną z kontraktem", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(
      response(200, {
        ...VALID_RESPONSE,
        prediction_interval_pln: { lower: 0, upper: 1 },
      })
    );

    await expect(predictPrice(PAYLOAD, { fetchImpl })).rejects.toBeInstanceOf(ApiError);
  });

  it("zgłasza brak połączenia z API", async () => {
    const fetchImpl = vi.fn().mockRejectedValue(new Error("offline"));

    await expect(predictPrice(PAYLOAD, { fetchImpl })).rejects.toMatchObject({
      message: expect.stringContaining("Nie można połączyć się"),
    });
  });
});
