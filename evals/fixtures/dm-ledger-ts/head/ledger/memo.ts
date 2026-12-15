/**
 * Remembers each invoice's computed total, so that reprinting an invoice
 * does not add its lines up again.
 */
export function memo<K, V>(compute: (key: K) => V): (key: K) => V {
  const seen = new Map<K, V>();
  return (key) => {
    if (!seen.has(key)) {
      seen.set(key, compute(key));
    }
    return seen.get(key)!;
  };
}
