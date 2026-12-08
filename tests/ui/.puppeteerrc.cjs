const { join } = require('node:path');

module.exports = {
  cacheDirectory: join(__dirname, '.browser-cache'),
  chrome: { skipDownload: true },
};
