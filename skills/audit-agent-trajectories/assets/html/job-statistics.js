"use strict";

function jobStatistics(message) {
    function median(values) {
        if (!values.length) return null;
        const ordered = values.slice().sort((left, right) => left - right);
        const middle = Math.floor(ordered.length / 2);
        return ordered.length % 2 ? ordered[middle] : (ordered[middle - 1] + ordered[middle]) / 2;
    }

    function mean(values) {
        return values.length ? values.reduce((sum, value) => sum + value, 0) / values.length : null;
    }

    function percentile(ordered, fraction) {
        const position = (ordered.length - 1) * fraction;
        const lower = Math.floor(position);
        const upper = Math.min(lower + 1, ordered.length - 1);
        return ordered[lower] + (ordered[upper] - ordered[lower]) * (position - lower);
    }

    let seed = message.seed >>> 0;
    function random() {
        seed = (Math.imul(1664525, seed) + 1013904223) >>> 0;
        return seed / 4294967296;
    }

    function summarize(series) {
        const byTask = new Map();
        for (const {task, value} of series.values) {
            if (!byTask.has(task)) byTask.set(task, []);
            byTask.get(task).push(value);
        }
        const clusters = [...byTask.values()];
        const statistic = series.mean ? mean : median;
        const distribution = [];
        for (let iteration = 0; clusters.length && iteration < message.samples; iteration++) {
            const sample = [];
            for (let draw = 0; draw < clusters.length; draw++) {
                const cluster = clusters[Math.floor(random() * clusters.length)];
                for (const value of cluster) sample.push(value);
            }
            distribution.push(statistic(sample));
        }
        distribution.sort((left, right) => left - right);

        const values = series.values.map(row => row.value);
        const observed = side => series.values.map(row => row[side]).filter(Number.isFinite);
        const ratios = series.values
            .filter(({left, right}) => Number.isFinite(left) && Number.isFinite(right) && left !== 0)
            .map(({left, right}) => right / left);
        return {
            label: series.label,
            unit: series.unit,
            leftMedian: median(observed("left")),
            rightMedian: median(observed("right")),
            ratio: median(ratios),
            n: values.length,
            denominator: series.denominator,
            tasks: clusters.length,
            excluded: series.excluded,
            estimate: statistic(values),
            interval: distribution.length ? [percentile(distribution, 0.025), percentile(distribution, 0.975)] : null,
        };
    }

    return {version: message.version, results: message.series.map(summarize)};
}
