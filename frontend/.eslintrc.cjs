module.exports = {
  root: true,
  env: { browser: true, es2020: true },
  extends: ["eslint:recommended", "plugin:@typescript-eslint/eslint-recommended", "plugin:react-hooks/recommended"],
  parser: "@typescript-eslint/parser",
  parserOptions: { ecmaVersion: 2020, sourceType: "module" },
  ignorePatterns: ["dist", "node_modules", ".eslintrc.cjs"],
  plugins: ["@typescript-eslint"],
  rules: { "no-unused-vars": "off", "@typescript-eslint/no-unused-vars": "error" },
};
