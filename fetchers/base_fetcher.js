/**
 * base_fetcher.js
 *
 * Shared fetch logic for every live data source: retries with backoff,
 * timeout handling, structured error logging, and a consistent output
 * envelope so downstream Python code never has to special-case a source.
 *
 * Every domain-specific fetcher (weather, forex, crypto, ...) extends this
 * class and only needs to implement `buildUrl()` and `parseResponse()`.
 * This is the piece that makes the integration "modular and reusable" —
 * onboarding a new API means writing ~15 lines, not a new pipeline.
 */

const fs = require('fs');
const path = require('path');

class BaseFetcher {
  constructor(sourceName, options = {}) {
    this.sourceName = sourceName;
    this.timeoutMs = (options.timeout_seconds || 8) * 1000;
    this.maxRetries = options.max_retries || 3;
    this.logDir = options.log_dir || path.join(__dirname, '..', 'logs');
    if (!fs.existsSync(this.logDir)) fs.mkdirSync(this.logDir, { recursive: true });
  }

  // Override in subclass
  buildUrl() {
    throw new Error('buildUrl() must be implemented by subclass');
  }

  // Override in subclass — return a plain object of extracted fields
  parseResponse(rawJson) {
    throw new Error('parseResponse() must be implemented by subclass');
  }

  log(level, message, meta = {}) {
    const entry = {
      timestamp: new Date().toISOString(),
      level,
      source: this.sourceName,
      message,
      ...meta,
    };
    const line = JSON.stringify(entry) + '\n';
    fs.appendFileSync(path.join(this.logDir, 'fetch.log'), line);
    if (level === 'ERROR') console.error(line.trim());
  }

  async fetchWithTimeout(url) {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), this.timeoutMs);
    try {
      const res = await fetch(url, { signal: controller.signal });
      clearTimeout(timer);
      if (!res.ok) {
        throw new Error(`HTTP ${res.status} ${res.statusText}`);
      }
      return await res.json();
    } catch (err) {
      clearTimeout(timer);
      throw err;
    }
  }

  async fetchWithRetry() {
    const url = this.buildUrl();
    let lastError = null;

    for (let attempt = 1; attempt <= this.maxRetries; attempt++) {
      try {
        const raw = await this.fetchWithTimeout(url);
        const parsed = this.parseResponse(raw);

        if (!parsed || Object.keys(parsed).length === 0) {
          throw new Error('Empty or malformed response after parsing');
        }

        this.log('INFO', 'Fetch succeeded', { attempt, url });
        return {
          source: this.sourceName,
          status: 'ok',
          fetched_at: new Date().toISOString(),
          attempt,
          data: parsed,
        };
      } catch (err) {
        lastError = err;
        const isTimeout = err.name === 'AbortError';
        this.log('ERROR', isTimeout ? 'Timeout' : 'Fetch failed', {
          attempt,
          error: err.message,
        });
        if (attempt < this.maxRetries) {
          const backoffMs = 500 * Math.pow(2, attempt - 1); // 500ms, 1s, 2s...
          await new Promise((r) => setTimeout(r, backoffMs));
        }
      }
    }

    // All retries exhausted — return a structured failure, not a thrown
    // exception, so the pipeline can log/report the gap without crashing.
    this.log('ERROR', 'All retries exhausted', { error: lastError.message });
    return {
      source: this.sourceName,
      status: 'error',
      fetched_at: new Date().toISOString(),
      error: lastError.message,
      data: null,
    };
  }
}

module.exports = BaseFetcher;
