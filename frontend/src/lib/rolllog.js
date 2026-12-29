import api from "./api.js";

// A sheet's roll log, kept by the server play log so it follows the
// character across browsers. Entries are newest first: {id, section, text,
// kind}.

const CAP = 30; // shown on the page (the server's default limit)

export const add = (log, entry) =>
  [entry, ...log.filter((e) => e.id !== entry.id)].slice(0, CAP);

export function latest(log) {
  const out = {};
  for (const e of log) if (e.section && !out[e.section]) out[e.section] = e;
  return out;
}

// One request at a time, so the server keeps the order rolled in, a load
// sees the notes before it, and the import can't run twice at once (per tab).
let queue = Promise.resolve();
const next = (job) => (queue = queue.then(job).catch(() => {}));

const post = (url, { section, text, kind }) =>
  api.post(url, { section, text, kind });

const stored = (key) => {
  try {
    return JSON.parse(localStorage.getItem(key)) || [];
  } catch (e) {
    return [];
  }
};

// The log this browser used to keep, sent once, oldest first. The key holds
// only what is still unsent, so a failure retries without doubles.
async function importLocal(url, key) {
  const left = stored(key);
  while (left.length) {
    await post(url, left[left.length - 1]);
    left.pop();
    localStorage.setItem(key, JSON.stringify(left));
  }
  localStorage.removeItem(key);
}

// Mixin for a sheet at /<game>/characters/:id. `path` is the game's API slug;
// `logKey` is the prefix of the old localStorage log (Mörk Borg's is "mb").
export default function rollLog(path, logKey = path) {
  return {
    data() {
      const id = this.$route.params.id;
      return {
        log: [],
        logUrl: `/api/${path}/characters/${id}/log/`,
        logKey: `${logKey}-log-${id}`,
      };
    },
    computed: {
      latest() {
        return latest(this.log);
      },
    },
    created() {
      const { logUrl, logKey } = this;
      return next(async () => {
        await importLocal(logUrl, logKey).catch(() => {});
        const server = await api.get(logUrl).then(
          (r) => r.data,
          () => []
        );
        // noted meanwhile, then not yet imported, then the server's
        this.log = [...this.log, ...stored(logKey), ...server].reduceRight(
          add,
          []
        );
      });
    },
    methods: {
      // the `log` entry of a command's response: the server already has it
      mergeLog(entry) {
        if (entry) this.log = add(this.log, entry);
      },
      // a roll made in the page: show it now, then save it
      // ponytail: notes still POST after a failed import, so the retried old
      // entries land as newest on the server. Accepted.
      note(section, text, kind = "") {
        const entry = { section, text, kind };
        this.mergeLog({ id: Date.now() + Math.random(), ...entry });
        const url = this.logUrl;
        return next(() => post(url, entry));
      },
    },
  };
}
