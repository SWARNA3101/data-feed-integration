const BaseFetcher = require('./base_fetcher');

class ForexFetcher extends BaseFetcher {
  constructor(config, options = {}) {
    super('forex', options);
    this.config = config;
  }

  buildUrl() {
    const { base_url, params } = this.config;
    const qs = new URLSearchParams(params).toString();
    return `${base_url}?${qs}`;
  }

  parseResponse(raw) {
    if (!raw.rates) return null;
    return {
      base: raw.base,
      date: raw.date,
      rates: raw.rates, // e.g. { INR: 83.1, EUR: 0.91, GBP: 0.78 }
    };
  }
}

module.exports = ForexFetcher;
