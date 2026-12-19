/**
 * The icon set, drawn inline.
 *
 * No icon font and no sprite fetched at runtime: the app has to work with no
 * network at all, and a missing glyph would leave a control unlabelled. Every
 * icon is one 24×24 viewBox, stroked in currentColor at the same weight as the
 * rest of the chrome, so they inherit colour and size from the button they sit
 * in. Two are filled instead — a play triangle and a stop square read as solid
 * shapes on every transport control ever made, and outlining them would be
 * novel in the bad way.
 */
export interface IconDef {
  d: string[]
  /** Filled rather than stroked. */
  fill?: boolean
}

export const ICONS = {
  'chevron-down': { d: ['M6 9.5 12 15.5 18 9.5'] },
  chevron: { d: ['M9.5 6 15.5 12 9.5 18'] },
  plus: { d: ['M12 5.5v13', 'M5.5 12h13'] },
  minus: { d: ['M5.5 12h13'] },
  close: { d: ['M18 6 6 18', 'M6 6l12 12'] },
  check: { d: ['M20 6.5 9.5 17 4 11.5'] },
  play: { d: ['M8 5.2v13.6L19 12z'], fill: true },
  stop: { d: ['M7.5 7.5h9v9h-9z'], fill: true },
  folder: {
    d: [
      'M3 7.2A1.7 1.7 0 0 1 4.7 5.5h3.9l2 2.4h6.7A1.7 1.7 0 0 1 19 9.6v7.7a1.7 1.7 0 0 1-1.7 1.7H4.7A1.7 1.7 0 0 1 3 17.3z',
    ],
  },
  retry: { d: ['M20.5 12a8.5 8.5 0 1 1-2.6-6.1', 'M20.5 3.6v5h-5'] },
  sliders: { d: ['M4 7h9', 'M17 7h3', 'M15 5v4', 'M4 17h3', 'M11 17h9', 'M9 15v4'] },
  link: {
    d: ['M10 14a4 4 0 0 0 5.7 0l3-3a4 4 0 0 0-5.7-5.7l-1 1', 'M14 10a4 4 0 0 0-5.7 0l-3 3a4 4 0 0 0 5.7 5.7l1-1'],
  },
  gear: {
    d: [
      'M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4z',
      'M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.6a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z',
    ],
  },
} satisfies Record<string, IconDef>

export type IconName = keyof typeof ICONS
