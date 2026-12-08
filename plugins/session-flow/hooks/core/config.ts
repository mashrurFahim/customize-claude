import type { EngineInterface } from 'claude-code'

import { configDir } from './platform'

// <config dir>/session-flow/config.json is flow.py's settings file. Modules read their
// on/off switches from its "modules" object ({"meter": false} hides the context meter). A module
// not listed is on. Nothing here writes the file: flow.py does (`flow.py config modules.meter false`).

export const MODULE_DEFAULTS: Record<string, boolean> = { flow: true, meter: true }

let switches: Record<string, boolean> = {}
/** The rest of config.json (soft_limit, router, opener), as read at the last load. */
let settings: Record<string, unknown> = {}

/** Reads config.json again. Call at session start and now and then; a bad file keeps the defaults. */
export async function loadModules($: EngineInterface) {
  const file = `${await configDir($)}/session-flow/config.json`
  try {
    if (!(await $.fs.exists(file))) {
      switches = {}
      settings = {}
      return
    }
    const json = JSON.parse(String(await $.fs.read(file))) as Record<string, unknown>
    settings = json && typeof json === 'object' ? json : {}
    const m = settings.modules
    const next: Record<string, boolean> = {}
    if (m && typeof m === 'object') for (const [k, v] of Object.entries(m)) if (typeof v === 'boolean') next[k] = v
    switches = next
  } catch {
    switches = {}
    settings = {}
  }
}

/** True when the module is switched on (config.json), else its default. */
export const moduleOn = (name: string) => switches[name] ?? MODULE_DEFAULTS[name] ?? false

/** A top-level config.json value as written there (soft_limit, router, opener); undefined when unset. */
export const value = (key: string): unknown => settings[key]
