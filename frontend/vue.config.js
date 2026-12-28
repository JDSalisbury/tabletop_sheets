module.exports = {
  css: {
    // Dart Sass deprecated the legacy JS API.
    loaderOptions: { sass: { api: "modern" } },
  },
  configureWebpack: {
    // ponytail: vue-loader 15.11 imports a default from plain <style> blocks
    // that only `export *`. Harmless; drop this once vue-loader fixes it.
    ignoreWarnings: [
      /export 'default' \(imported as 'style\d+'\) was not found/,
    ],
  },
};
