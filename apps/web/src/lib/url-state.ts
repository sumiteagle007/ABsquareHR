"use client";

import { parseAsString, parseAsStringLiteral, useQueryState } from "nuqs";

export function useUrlTab(defaultValue: string, key = "tab") {
  const [value, setValue] = useQueryState(key, parseAsString.withDefault(defaultValue));
  return [value, (next: string) => void setValue(next)] as const;
}

export function useUrlEnum<T extends string>(
  key: string,
  values: readonly T[],
  defaultValue: T
) {
  const [value, setValue] = useQueryState(key, parseAsStringLiteral(values).withDefault(defaultValue));
  return [value, (next: T) => void setValue(next)] as const;
}
