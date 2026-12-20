// Tests for the loan math in index.html (pmt and amort).
// The functions are read straight out of index.html, so the tests always check
// the code the page actually runs. No dependencies.
//
//   Node:   node tests/calc.test.js
//   macOS:  /System/Library/Frameworks/JavaScriptCore.framework/Versions/Current/Helpers/jsc tests/calc.test.js
// Run from the project root. Exits non-zero on failure.
//
// Reference values were computed independently with the closed-form formulas
//   payment  = P*r / (1 - (1+r)^-n)
//   balance_k = P*(1+r)^k - payment*((1+r)^k - 1)/r
// and are not derived from the page's code.

var isNode = typeof process !== "undefined" && process.versions && process.versions.node;
var read = isNode ? function (p) { return require("fs").readFileSync(p, "utf8"); } : readFile;
var log = isNode ? console.log : print;

// Pull "function name(...){...}" out of the page source by matching braces.
function extract(src, name) {
  var start = src.indexOf("function " + name + "(");
  if (start < 0) throw new Error("function " + name + " not found in index.html");
  var i = src.indexOf("{", start), depth = 0;
  for (; i < src.length; i++) {
    if (src[i] === "{") depth++;
    else if (src[i] === "}" && --depth === 0) return src.slice(start, i + 1);
  }
  throw new Error("unbalanced braces in " + name);
}

var html = read("index.html");
var calc = (new Function(extract(html, "pmt") + "\n" + extract(html, "amort") + "\nreturn {pmt: pmt, amort: amort};"))();
var pmt = calc.pmt, amort = calc.amort;

var passed = 0, failed = 0;
function near(label, got, want, tol) {
  if (typeof got === "number" && Math.abs(got - want) <= tol) { passed++; return; }
  failed++;
  log("FAIL " + label + ": got " + got + ", want " + want + " (±" + tol + ")");
}
function test(name, fn) {
  try { fn(); } catch (e) { failed++; log("FAIL " + name + ": threw " + e); }
}
var CENT = 0.005, DOLLAR = 1;

test("pmt: known payments", function () {
  near("$360,000 at 7.15% / 30y", pmt(0.0715 / 12, 360, 360000), 2431.4643, CENT);
  near("$350,000 at 7.00% / 30y", pmt(0.07 / 12, 360, 350000), 2328.5587, CENT);
  near("$350,000 at 6.50% / 30y", pmt(0.065 / 12, 360, 350000), 2212.2381, CENT);
  near("$200,000 at 5.00% / 15y", pmt(0.05 / 12, 180, 200000), 1581.5873, CENT);
});

test("pmt: zero rate is straight division", function () {
  near("$360,000 at 0% / 30y", pmt(0, 360, 360000), 1000, 1e-9);
});

test("amort: Scenario A defaults ($450k price, $90k down, 7.15%, 30y)", function () {
  var a = amort(450000, 90000, 7.15, 30, 30);
  near("loan", a.loan, 360000, 0);
  near("down", a.down, 90000, 0);
  near("payment", a.p, 2431.4643, CENT);
  near("total interest", a.interest, 515327.16, DOLLAR);
  near("total paid", a.total, 875327.16, DOLLAR);
  near("rows (year 0..30)", a.rows.length, 31, 0);
  near("balance year 0", a.rows[0].bal, 360000, 0);
  near("balance year 1", a.rows[1].bal, 356447.51, DOLLAR);
  near("balance year 10", a.rows[10].bal, 310005.97, DOLLAR);
  near("balance year 30", a.rows[30].bal, 0, 0);
  near("year-1 interest = 12 payments - principal repaid", a.rows[1].yi, 12 * 2431.4643 - (360000 - 356447.51), DOLLAR);
  near("cumulative interest at year 30 = total interest", a.rows[30].cum, a.interest, DOLLAR);
});

test("amort: Scenario B defaults ($450k price, $135k down, 6.65%, 30y)", function () {
  var b = amort(450000, 135000, 6.65, 30, 30);
  near("loan", b.loan, 315000, 0);
  near("payment", b.p, 2022.1893, CENT);
  near("total interest", b.interest, 412988.16, DOLLAR);
  near("balance year 10", b.rows[10].bal, 268041.92, DOLLAR);
});

test("amort: 15-year loan charted over 30 years", function () {
  var s = amort(250000, 50000, 5, 15, 30);
  near("payment", s.p, 1581.5873, CENT);
  near("balance year 1", s.rows[1].bal, 190812.30, DOLLAR);
  near("balance year 15", s.rows[15].bal, 0, 0);
  near("no interest after payoff (year 16)", s.rows[16].yi, 0, 0);
  near("balance stays 0 at year 30", s.rows[30].bal, 0, 0);
  near("cumulative interest flat after payoff", s.rows[30].cum, s.rows[15].cum, 0);
  near("cumulative interest = total interest", s.rows[15].cum, 84685.71, DOLLAR);
});

test("amort: down payment at or above price", function () {
  var z = amort(300000, 350000, 7, 30, 30);
  near("loan", z.loan, 0, 0);
  near("down capped at price", z.down, 300000, 0);
  near("payment", z.p, 0, 0);
  near("interest", z.interest, 0, 0);
});

test("amort: zero rate", function () {
  var z = amort(400000, 40000, 0, 30, 30);
  near("payment", z.p, 1000, 1e-9);
  near("interest", z.interest, 0, 1e-6);
  near("balance year 15", z.rows[15].bal, 180000, 1e-6);
});

log(passed + " passed, " + failed + " failed");
if (failed) { if (isNode) process.exit(1); else throw new Error(failed + " failed"); }
