import { describe, expect, it } from "vitest";

import { INITIAL_FORM, validateForm } from "./validation.js";

const VALID_FORM = {
  ...INITIAL_FORM,
  make: "Toyota",
  model: "Corolla",
  year: "2020",
  mileage_km: "65000",
  engine_cc: "1798",
  engine_power_km: "122",
  fuel_type: "Hybryda",
  gearbox: "Automatyczna",
  transmission: "Napęd na przednie koła",
  body_type: "Hatchback",
  region: "Mazowieckie",
  asking_price_pln: "64000",
};

describe("validateForm", () => {
  it("zwraca payload zgodny z kontraktem API", () => {
    const { errors, payload } = validateForm(VALID_FORM);

    expect(errors).toEqual({});
    expect(payload).toEqual({
      make: "Toyota",
      model: "Corolla",
      year: 2020,
      mileage_km: 65000,
      engine_cc: 1798,
      engine_power_km: 122,
      fuel_type: "Hybryda",
      gearbox: "Automatyczna",
      transmission: "Napęd na przednie koła",
      body_type: "Hatchback",
      region: "Mazowieckie",
      damaged: null,
      no_accident: null,
      service_aso: null,
      first_owner: null,
      registered_pl: null,
      imported: null,
      asking_price_pln: 64000,
    });
    expect(payload).not.toHaveProperty("new_used");
  });

  it("zamienia stan i historię na wartości true/false/null", () => {
    const { errors, payload } = validateForm({
      ...VALID_FORM,
      damaged: "yes",
      no_accident: "no",
      service_aso: "unknown",
    });

    expect(errors).toEqual({});
    expect(payload.damaged).toBe(true);
    expect(payload.no_accident).toBe(false);
    expect(payload.service_aso).toBeNull();
  });

  it("zamienia puste pola opcjonalne na null", () => {
    const { errors, payload } = validateForm({
      ...VALID_FORM,
      engine_cc: "",
      fuel_type: "",
      gearbox: "",
    });

    expect(errors).toEqual({});
    expect(payload.engine_cc).toBeNull();
    expect(payload.fuel_type).toBeNull();
    expect(payload.gearbox).toBeNull();
  });

  it("wymaga marki, modelu, roku, przebiegu i ceny ofertowej", () => {
    const { errors, payload } = validateForm(INITIAL_FORM);

    expect(payload).toBeNull();
    for (const field of ["make", "model", "year", "mileage_km", "asking_price_pln"]) {
      expect(errors[field]).toBeTruthy();
    }
  });

  it("odrzuca wartości poza zakresem API", () => {
    const { errors, payload } = validateForm({
      ...VALID_FORM,
      year: "1949",
      mileage_km: "2000001",
      engine_cc: "400",
      engine_power_km: "3000",
      asking_price_pln: "999",
    });

    expect(payload).toBeNull();
    expect(errors.year).toMatch(/1950/);
    expect(errors.mileage_km).toMatch(/0–2\s000\s000/);
    expect(errors.engine_cc).toMatch(/500/);
    expect(errors.engine_power_km).toMatch(/20/);
    expect(errors.asking_price_pln).toMatch(/1 000/);
  });

  it("odrzuca niecałkowity rok i przebieg", () => {
    const { errors } = validateForm({
      ...VALID_FORM,
      year: "2020.5",
      mileage_km: "1000.5",
    });

    expect(errors.year).toBe("Wpisz liczbę całkowitą.");
    expect(errors.mileage_km).toBe("Wpisz liczbę całkowitą.");
  });
});
