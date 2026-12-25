/**
 * Joins a class that is spread over several files: copies the methods of the
 * parts into the first class and returns it. A name may exist only once.
 */
export function caMixin(target, ...parts) {
  for (const part of parts) {
    const { constructor: _own, ...methods } = Object.getOwnPropertyDescriptors(part.prototype);
    for (const name of Reflect.ownKeys(methods)) {
      if (Object.hasOwn(target.prototype, name)) throw new Error(`${part.name}: ${String(name)} already exists in ${target.name}`);
    }
    Object.defineProperties(target.prototype, methods);
  }
  return target;
}

