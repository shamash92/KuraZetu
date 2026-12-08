const {defineConfig, globalIgnores} = require("eslint/config");
const tseslint = require("typescript-eslint");
const pluginQuery = require("@tanstack/eslint-plugin-query");
const reactHooks = require("eslint-plugin-react-hooks");

module.exports = defineConfig([
    globalIgnores(["staticfiles/*", "static/*", "dist/*"]),
    tseslint.configs.recommended,
    reactHooks.configs.flat.recommended,
    // Recommended, not recommended-strict: the strict set requires
    // `queryOptions` factories, and this project keeps every TanStack
    // configuration inline in the component that consumes it. These stay
    // errors — a missing query-key dependency serves stale data to the wrong
    // person.
    pluginQuery.configs["flat/recommended"],
    {
        rules: {
            // Old findings: warn until fixed, then set back to "error".
            "prefer-const": "warn",
            "@typescript-eslint/no-explicit-any": "off",
            "@typescript-eslint/no-unused-vars": "warn",
            "react-hooks/exhaustive-deps": "warn",
            "react-hooks/set-state-in-effect": "warn",
            "react-hooks/incompatible-library": "warn",
        },
    },
]);
