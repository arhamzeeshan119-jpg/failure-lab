const { add, multiply, isEven, evens, divide } = require("../src/calc");

test("adds two numbers", () => {
  expect(add(2, 3)).toBe(5);
});

test("multiplies two numbers", () => {
  expect(multiply(4, 5)).toBe(20);
});

test("detects even numbers", () => {
  expect(isEven(10)).toBe(true);
  expect(isEven(7)).toBe(false);
});

test("keeps only even numbers", () => {
  expect(evens([1, 2, 3, 4])).toEqual([2, 4]);
});

test("divides numbers and rejects division by zero", () => {
  expect(divide(10, 2)).toBe(5);
  expect(() => divide(1, 0)).toThrow("Division by zero");
});
