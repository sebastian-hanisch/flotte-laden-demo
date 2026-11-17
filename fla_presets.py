"""Permalink (Begrenzen), Presets und Zufalls-Seed-Button (Standardmuster aus dem Demo-Portfolio)."""

import random
from dataclasses import dataclass

import streamlit as st

import fla_constants as C


@dataclass(frozen=True)
class SettingSpec:
    url_param: str
    caster: type
    default: object
    lo: float | None = None
    hi: float | None = None
    choices: tuple | None = None


SETTING_SPECS = {
    "n_slider": SettingSpec("n", int, C.DEFAULT_N, C.N_MIN, C.N_MAX),
    "family_select": SettingSpec("fam", str, "nacht", choices=C.FAMILIES),
    "sigma_slider": SettingSpec("sig", float, C.DEFAULT_SIGMA, C.SIGMA_MIN, C.SIGMA_MAX),
    "price_select": SettingSpec("price", str, "volatil", choices=C.PRICE_FORMS),
    "c_slider": SettingSpec("c", float, C.DEFAULT_C, C.C_MIN, C.C_MAX),
    "w_slider": SettingSpec("w", float, C.DEFAULT_W, C.W_MIN, C.W_MAX),
    "lead_slider": SettingSpec("lead", float, C.DEFAULT_LEAD_H, C.LEAD_MIN_H, C.LEAD_MAX_H),
    "err_arr_slider": SettingSpec("ea", int, 0, 0, C.ERR_ARR_MAX_MIN),
    "err_dep_slider": SettingSpec("ed", int, 0, 0, C.ERR_DEP_MAX_MIN),
    "err_energy_slider": SettingSpec("ee", int, 0, 0, C.ERR_ENERGY_MAX_PCT),
    "res_energy_slider": SettingSpec("re", int, 0, 0, C.RESERVE_ENERGY_MAX_PCT),
    "res_time_slider": SettingSpec("rt", int, 0, 0, C.RESERVE_TIME_MAX_H),
    "rule_select": SettingSpec("rule", str, "LLF", choices=C.RULES + ("MPC",)),
    "seed_input": SettingSpec("seed", int, C.DEFAULT_SEED, 0, C.SEED_MAX),
}
PRESET_KEYS = {
    "n": "n_slider", "family": "family_select", "sigma_h": "sigma_slider", "price": "price_select", "c": "c_slider", "w": "w_slider",
    "lead_h": "lead_slider", "err_arr": "err_arr_slider", "err_dep": "err_dep_slider", "err_energy": "err_energy_slider",
    "res_energy": "res_energy_slider", "res_time": "res_time_slider", "rule_view": "rule_select", "seed": "seed_input",
}


def init_session_state_defaults():
    for state_key, spec in SETTING_SPECS.items():
        if state_key not in st.session_state:
            st.session_state[state_key] = spec.default


def bounds(state_key):
    spec = SETTING_SPECS[state_key]
    return spec.lo, spec.hi


def load_permalink_settings():
    """Einmal je Sitzung: Werte aus der Adresszeile übernehmen, auf die Reglergrenzen begrenzt (Auswahllisten: nur gültige Einträge)."""
    if "permalink_loaded" in st.session_state:
        return
    qp = st.query_params
    for state_key, spec in SETTING_SPECS.items():
        if spec.url_param in qp:
            try:
                value = spec.caster(qp[spec.url_param])
            except (ValueError, TypeError):
                continue
            if spec.choices is not None and value not in spec.choices:
                continue
            if spec.lo is not None:
                value = max(spec.lo, value)
            if spec.hi is not None:
                value = min(spec.hi, value)
            st.session_state[state_key] = value
    st.session_state["permalink_loaded"] = True


def sync_query_params(values):
    """`values`: {state_key: aktueller Wert}; die Adresszeile spiegelt die Konfiguration."""
    try:
        for state_key, value in values.items():
            st.query_params[SETTING_SPECS[state_key].url_param] = str(value)
    except Exception:
        pass


def apply_preset(name):
    """Ein Preset setzt die genannten Regler; alle übrigen kehren auf den Standard zurück (sonst bliebe das Szenario eine Mischung)."""
    for key, state_key in PRESET_KEYS.items():
        st.session_state[state_key] = C.PRESETS[name].get(key, SETTING_SPECS[state_key].default)


def aktives_preset():
    """Name des Presets, dessen Werte GENAU den aktuellen Einstellungen entsprechen, sonst None.

    Zustandslos: verglichen wird jeder Regler aus SETTING_SPECS (ein Preset ohne Eintrag für einen Regler meint dessen
    Standardwert) mit dem Session State. Ein später ergänzter Regler braucht nur seinen Eintrag in SETTING_SPECS,
    dann hebt auch seine Änderung die Markierung auf (tests/test_layout.py prüft das für jeden Regler)."""
    preset_key_of = {state_key: key for key, state_key in PRESET_KEYS.items()}
    for name, preset in C.PRESETS.items():
        if all(
            st.session_state.get(state_key, spec.default) == preset.get(preset_key_of.get(state_key), spec.default)
            for state_key, spec in SETTING_SPECS.items()
        ):
            return name
    return None


def sidebar_presets():
    """Schnellstart oben in der Seitenleiste; das aktive Preset ist hervorgehoben (`type="primary"`)."""
    if not C.PRESETS:
        return
    st.header("🎯 Schnellstart")
    st.caption("Ein Beispielszenario laden: setzt die genannten Regler, alle übrigen gehen auf den Standard zurück.")
    aktiv = aktives_preset()
    for name in C.PRESETS:
        st.button(
            name, width="stretch", on_click=apply_preset, args=(name,), help=C.PRESET_HELP.get(name, ""), key=f"preset_{name}",
            type="primary" if aktiv == name else "secondary",
        )


def randomize_seed():
    st.session_state["seed_input"] = random.randint(0, C.SEED_MAX)
