// The server's answer on the ARC draft, as the create page holds it.

// Nothing of an earlier check is kept: its budget no longer fits the draft.
export const failedCheck = (problems) => ({
  valid: false,
  unchecked: true,
  problems: problems.length
    ? problems
    : ["Couldn't check the hero. Is the backend running?"],
});

// null until a check has passed through: there is no budget to show
export const budgetOf = (check, mode) =>
  !check || check.unchecked
    ? null
    : check[mode === "points" ? "point_budget" : "dice_budget"] || 0;
