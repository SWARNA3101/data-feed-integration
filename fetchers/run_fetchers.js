/**
 * run_fetchers.js
 *
 * Reads config/sources.yaml, runs every enabled fetcher, and writes
 * each result to pipeline/raw/<source>_<timestamp>.json.
 * The Python pipeline picks these files up for validation + transformation.
 *
 * Usage:
 *   node fetchers/run_fetchers.js
 */

const fs = require('fs');
const path = require('path');
const yaml = require('js-yaml');

const WeatherFetcher = require('./weather_fetcher');
const ForexFetcher = require('./forex_fetcher');
const CryptoFetcher = require('./crypto_fetcher');

const FETCHER_REGISTRY = {
  weather: WeatherFetcher,
  forex: ForexFetcher,
  crypto: CryptoFetcher,
};

async function main() {
  const configPath = path.join(__dirname, '..', 'config', 'sources.yaml');
  const config = yaml.load(fs.readFileSync(configPath, 'utf8'));

  const rawDir = path.join(__dirname, '..', 'pipeline', 'raw');
  if (!fs.existsSync(rawDir)) fs.mkdirSync(rawDir, { recursive: true });

  const logDir = path.join(__dirname, '..', config.output.log_dir);

  const results = [];

  for (const [name, sourceConfig] of Object.entries(config.sources)) {
    const FetcherClass = FETCHER_REGISTRY[name];
    if (!FetcherClass) {
      console.warn(`No fetcher registered for source "${name}", skipping.`);
      continue;
    }

    const fetcher = new FetcherClass(sourceConfig, {
      timeout_seconds: sourceConfig.timeout_seconds,
      max_retries: sourceConfig.max_retries,
      log_dir: logDir,
    });

    console.log(`Fetching ${name}...`);
    const result = await fetcher.fetchWithRetry();
    results.push(result);

    const outFile = path.join(rawDir, `${name}_latest.json`);
    fs.writeFileSync(outFile, JSON.stringify(result, null, 2));

    console.log(`  -> ${result.status.toUpperCase()} (${outFile})`);
  }

  const summary = {
    run_at: new Date().toISOString(),
    total_sources: results.length,
    succeeded: results.filter((r) => r.status === 'ok').length,
    failed: results.filter((r) => r.status === 'error').length,
  };
  console.log('\nRun summary:', summary);

  fs.writeFileSync(
    path.join(rawDir, 'run_summary.json'),
    JSON.stringify(summary, null, 2)
  );
}

main().catch((err) => {
  console.error('Fatal error in run_fetchers.js:', err);
  process.exit(1);
});
