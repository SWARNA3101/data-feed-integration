const BaseFetcher = require('./base_fetcher');

class CryptoFetcher extends BaseFetcher {
  constructor(config, options = {}) {
    super('crypto', options);
    this.config = config;
  }

  buildUrl() {
    const { base_url, params } = this.config;
    const qs = new URLSearchParams(params).toString();
    return `${base_url}?${qs}`;
  }

  parseResponse(raw) {
    if (!raw || Object.keys(raw).length === 0) return null;
    return { prices: raw }; // e.g. { bitcoin: {usd: ..., inr: ...}, ethereum: {...} }
  }
}

module.exports = CryptoFetcher;
