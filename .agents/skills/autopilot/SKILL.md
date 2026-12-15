---
name: autopilot
description: Create a full implementation plan, think step-by-step, and execute in an autonomous test-fix loop until complete.
---

# Autopilot

1. **Deep Planning:** Analyze the entire request and codebase first. Generate a comprehensive `implementation_plan.md` breaking the work into small, sequential milestones.
2. **Autonomous Execution Loop:** For each milestone in `task.md`:
   - Think carefully about edge cases before writing code.
   - Implement the code cleanly across all required files.
   - Run the build, linter, or test suite in the terminal to verify it works.
   - **Self-Correction Loop:** If any error or test failure occurs, read the stack trace, diagnose the root cause, patch the code, and re-run verification until it passes with zero errors before moving to the next milestone.
3. **Final Verification:** Do not stop until every item in `task.md` is checked off and verified end-to-end.
