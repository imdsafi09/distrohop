A small workspace written for Humble the way many real packages were. CI builds it as-is on
Humble, shows that it does not build on newer versions, then runs `distrohop fix` and builds it
again there. Keep it free of things distrohop can't fix on its own, so the "after" build must pass.
