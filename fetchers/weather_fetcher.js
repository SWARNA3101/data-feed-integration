const BaseFetcher = require('./base_fetcher');

class WeatherFetcher extends BaseFetcher {
  constructor(config, options = {}) {
    super('weather', options);
    this.config = config; // base_url + params from sources.yaml
  }

  buildUrl() {
    const { base_url, params } = this.config;
    const qs = new URLSearchParams(params).toString();
    return `${base_url}?${qs}`;
  }

  parseResponse(raw) {
    if (!raw.current) return null;
    return {
      temperature_c: raw.current.temperature_2m,
      humidity_pct: raw.current.relative_humidity_2m,
      wind_speed_kmh: raw.current.wind_speed_10m,
      observed_at: raw.current.time,
    };
  }
}

module.exports = WeatherFetcher;
