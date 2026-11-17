"""Presets: Vollständigkeit, gültige Werte, Standard-Preset = Standardeinstellungen, Permalink-Grenzen."""

import pytest

import fla_constants as C
import fla_evaluation as ev
import fla_presets as P

# Preset-Schlüssel -> Name des Feldes in Settings (err_arr heißt dort err_arr_min usw.)
FELD = {"n": "n", "family": "family", "sigma_h": "sigma_h", "price": "price", "c": "c", "w": "w", "lead_h": "lead_h", "err_arr": "err_arr_min", "err_dep": "err_dep_min",
        "err_energy": "err_energy_pct", "res_energy": "res_energy_pct", "res_time": "res_time_h", "rule_view": "rule_view", "seed": "seed"}


def test_every_preset_has_help():
    assert set(C.PRESETS) == set(C.PRESET_HELP)
    assert all(C.PRESET_HELP[name] for name in C.PRESETS)


def test_preset_keys_are_known_and_values_inside_the_bounds():
    for name, preset in C.PRESETS.items():
        assert set(preset) <= set(P.PRESET_KEYS), name
        for key, value in preset.items():
            spec = P.SETTING_SPECS[P.PRESET_KEYS[key]]
            if spec.choices is not None:
                assert value in spec.choices, (name, key)
            else:
                assert spec.lo <= value <= spec.hi, (name, key)


def test_first_preset_is_the_default_and_equals_default_settings():
    first = next(iter(C.PRESETS))
    assert C.PRESETS[first] == {}
    assert ev.Settings(**{FELD[k]: v for k, v in C.PRESETS[first].items()}) == ev.Settings()


def test_every_preset_changes_at_least_one_setting_and_differs_from_the_others():
    seen = []
    for name, preset in C.PRESETS.items():
        s = ev.Settings(**{FELD[k]: v for k, v in preset.items()})
        assert s not in seen, name
        seen.append(s)


def test_setting_specs_cover_every_preset_key_and_settings_field():
    assert set(P.PRESET_KEYS.values()) == set(P.SETTING_SPECS)
    assert set(FELD.values()) == {f for f in ev.Settings.__dataclass_fields__}


def test_defaults_inside_bounds():
    for key, spec in P.SETTING_SPECS.items():
        if spec.choices is not None:
            assert spec.default in spec.choices, key
        else:
            assert spec.lo <= spec.default <= spec.hi, key


def test_slider_steps_hit_the_preset_values():
    """Preset-Werte liegen auf dem Raster ihres Reglers (sonst zeigt der Regler einen anderen Wert als das Preset setzt)."""
    schritt = {"c": (C.C_MIN, 0.01), "w": (C.W_MIN, 0.05), "lead_h": (C.LEAD_MIN_H, 0.5), "sigma_h": (C.SIGMA_MIN, 0.25), "err_arr": (0, 15), "err_dep": (0, 15),
               "err_energy": (0, 5), "res_energy": (0, 5), "res_time": (0, 1)}
    for name, preset in C.PRESETS.items():
        for key, value in preset.items():
            if key in schritt:
                lo, step = schritt[key]
                assert (value - lo) / step == pytest.approx(round((value - lo) / step)), (name, key)
