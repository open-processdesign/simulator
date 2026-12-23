/** The number keypad of iPhones has no minus sign, so they get the full keyboard for numbers. */
export const NUMBER_KEYPAD = /iPhone|iPod/.test(navigator.userAgent) ? undefined : "decimal" as const;
