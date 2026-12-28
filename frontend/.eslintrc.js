module.exports = {
  root: true,
  env: {
    node: true,
  },
  extends: ["plugin:vue/essential", "@vue/prettier"],
  rules: {
    "no-console": process.env.NODE_ENV === "production" ? "error" : "off",
    "no-debugger": process.env.NODE_ENV === "production" ? "error" : "off",
    // new in eslint-plugin-vue 8; existing code predates them
    "vue/multi-word-component-names": "off",
    "vue/no-mutating-props": "warn",
  },
  parserOptions: {
    parser: "@babel/eslint-parser",
  },
};
