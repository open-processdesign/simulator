/** Version of the Pyodide distribution; must match the `pyodide` npm package. */
export const PYODIDE_VERSION = "314.0.8";
export const PYODIDE_CDN = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;

/**
 * Pure-Python wheels (pinned; MIT licensed). Full addresses: the package index does not have to be asked,
 * and they can be kept for use without a network (T173).
 */
export const PYPI_WHEELS = [
  "https://files.pythonhosted.org/packages/ee/d3/40646ac276d7d06abd4e8a796efcb44e9cb1fc0b66aaed54be5d4675fc6d/fluids-1.3.1-py3-none-any.whl",
  "https://files.pythonhosted.org/packages/22/f5/59eea489c5faf02e651744057bb93d89aacf6c3c3f404abbc4217b7ceae1/chemicals-1.5.2-py3-none-any.whl",
  "https://files.pythonhosted.org/packages/16/e2/64dae8ca4cd2318a49428222646618318def328d2ebe7d64d77aeb12be26/thermo-0.6.1-py3-none-any.whl",
  "https://files.pythonhosted.org/packages/4f/b8/84e47b2d80bffa75ce1aa63a9b2ef8d05bc602b57d212fbb5802666f3027/ht-1.2.0-py3-none-any.whl",
];
