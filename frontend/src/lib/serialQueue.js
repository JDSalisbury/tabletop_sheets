// Runs async jobs one at a time, in the order given. `onBusy` hears true while
// any job is queued or running; it is set before the job starts.
export default function serialQueue(onBusy) {
  let tail = Promise.resolve();
  let pending = 0;
  return (job) => {
    pending += 1;
    onBusy(true);
    const done = tail.then(job).finally(() => onBusy(--pending > 0));
    tail = done.catch(() => {});
    return done;
  };
}
