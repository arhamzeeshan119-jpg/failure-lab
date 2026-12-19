function add(a, b) {
  return a + b;
}

function multiply(a, b) {
  return a * b;
}

function isEven(n) {
  return n % 2 === 0;
}

function evens(list) {
  return list.filter((x) => x % 2 === 0);
}

function divide(a, b) {
  if (b === 0) throw new Error("Division by zero");
  return a / b;
}

module.exports = { add, multiply, isEven, evens, divide };
