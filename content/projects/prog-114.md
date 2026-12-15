---
title: "Project: A bank-account simulator"
lead: "Model a small bank with objects: accounts that guard their own rules, savings that earn interest, transfers that never lose money, and a history that explains every cent."
---

A bank is the classic example for object-oriented programming, and for good reason. It
is full of **things** with their own state (accounts, transactions), **rules** that must
never break (no balance below its limit, every cent accounted for), **families** of
similar things that differ in a few ways (current and savings accounts), and **parts**
that work together (a bank *has* accounts; an account *has* a history). Real banking
software is enormous, but its core ideas fit in a couple of hundred lines of Python. In
this project you'll build that core and run a year of simulated banking through it, using
every idea from this module: classes and methods, special methods, inheritance,
composition, dataclasses and custom exceptions.

## What you'll build

A program that simulates a bank month by month. It opens current and savings accounts,
takes deposits and withdrawals, moves money between accounts, adds interest and charges
fees at the end of each month, refuses anything that breaks the rules, and prints
statements. A run might end like this:

```text
month 10: refused: ACC-0003: overdraft limit is 500.00
Statement for ACC-0002 (Ada, savings)
  m  kind               amount     balance  note
  1  transfer in        500.00      500.00  monthly saving
  1  interest             2.50      502.50  6.00% a year
  2  transfer in        500.00    1,002.50  monthly saving
  2  interest             5.01    1,007.51  6.00% a year
  ...
 12  interest            30.84    6,198.63  6.00% a year
Closing balance: 6,198.63

CurrentAccount('ACC-0001', 'Ada', balance=12,000.00)
SavingsAccount('ACC-0002', 'Ada', balance=6,198.63)
CurrentAccount('ACC-0003', 'Bo', balance=1,205.00)
bank holds 19,403.63 | consistent: True
```

## Specification

Your program must have the following parts. The names are suggestions, but keeping them
lets you use the tests in *How to test* unchanged.

1. **Money in cents.** Store every amount as a whole number of **cents** (`int`), never as
   a `float`, and write a function `fmt(cents)` that shows it as `1,234.56` (with a minus
   sign for negative amounts and two digits of cents: `fmt(5)` is `"0.05"`).
2. **Transactions.** A `Transaction` is a **frozen dataclass** with the month it happened
   in, its kind (`"deposit"`, `"withdrawal"`, `"interest"`, `"fee"`, `"transfer in"`,
   `"transfer out"`), its amount (positive for money in, negative for money out), the
   balance after it, and an optional note. A zero amount is refused with `ValueError`.
3. **Errors.** A base exception `BankError` with subclasses `InsufficientFunds`,
   `WithdrawalLimit` and `UnknownAccount`. Non-positive or non-whole amounts raise
   `ValueError`.
4. **Accounts.** A base class `Account` with a number, an owner, a balance and a history:
   `deposit(amount, note="")`, `withdraw(amount, note="")`, `balance()`, `history()`
   (a copy that callers can't use to change the account), `statement()` and a
   `__repr__`. A refused operation changes nothing. A plain account may not go below zero.
5. **Current accounts.** `CurrentAccount` may go below zero down to an agreed
   `overdraft` limit, and at the end of each month in which it is overdrawn it pays a fee
   of 5.00.
6. **Savings accounts.** `SavingsAccount` has an annual interest rate and allows at most
   `max_withdrawals` (default 3) withdrawals a month; the fourth raises
   `WithdrawalLimit`. At the end of each month it earns
   `round(balance * annual_rate / 12)` cents of interest (if positive) and its withdrawal
   count resets.
7. **The bank.** A `Bank` **has** the accounts. It opens accounts with unique numbers
   `ACC-0001`, `ACC-0002`, ...; finds an account by number (`UnknownAccount` if there is
   none); **transfers** money between two accounts so that either both sides happen or
   neither does; runs `month_end()` for every account and then moves its clock to the next
   month; and reports its total holdings.
8. **Consistency.** A method `Bank.check()` asserts that, for every account, the balance
   equals the sum of the amounts in its history, and that each transaction's
   `balance_after` is the running total. It must pass after any sequence of operations.
9. **A simulation.** Run at least 12 months with salaries, rent, savings transfers and at
   least one refused request, then print statements and a summary.

## Leads

**First step.** Before any class, write `fmt` and a few `assert`s for it. Then write the
`Transaction` dataclass and make one by hand: `Transaction(1, "deposit", 5000, 5000)`.
Print it and its `repr`. Everything else stores these.

### Milestone 1: one account, one rule, one door

Write `Account` with `deposit`, `withdraw` and `balance`, keeping the balance and the
history in underscored attributes. Make every change of balance go through a **single**
internal method that also appends the transaction, so that the balance and the history
can never disagree.

:::hint
A method such as `_record(self, kind, amount, note)` that does
`self._balance += amount` and then appends `Transaction(month, kind, amount,
self._balance, note)` is the one door (lesson 1's invariants, lesson 5's "change both
sides in one place"). `deposit` and `withdraw` check their arguments **first** and only
then call `_record`. `history()` should return `tuple(self._history)` or a copy of the
list (lesson 2's aliasing warning).
:::

### Milestone 2: refusals with meaning

Add the exception classes and make `withdraw` raise `InsufficientFunds` when the money
isn't there. Check that a refused withdrawal leaves both the balance and the history
untouched.

:::hint
Exception classes need only a docstring or `pass` (lesson 4). Make `BankError` the
parent so that the simulation can catch "any bank refusal" with one `except BankError`,
while a genuine bug (a `TypeError`, say) still stops the program. Write the check as a
separate method, for example `_check_withdrawal(amount)`: the next milestone overrides it.
:::

### Milestone 3: two kinds of account

Write `CurrentAccount` and `SavingsAccount` as subclasses. Each changes the withdrawal
rule and adds its own end-of-month behaviour. Try not to copy any code from `Account`.

:::hint
Use the **template method** pattern from lesson 4: `Account.withdraw` calls hook methods
(`_check_withdrawal` before the change, perhaps `_after_withdrawal` after it) and the
base `month_end` does nothing. `CurrentAccount` overrides `_check_withdrawal` to allow
the overdraft; `SavingsAccount` overrides it to count withdrawals and then calls
`super()._check_withdrawal(amount)` for the usual balance check. Every subclass
`__init__` begins with `super().__init__(...)`.
:::

### Milestone 4: the bank and its clock

Write `Bank`, which opens accounts, numbers them, finds them and runs the month end.
Transactions must record the bank's current month, but an account shouldn't have to know
about the whole bank to find it out.

:::hint
Composition (lesson 5): the bank keeps a dictionary from number to account. For the
month, give each account a small **function** that returns the bank's current month
(for example the bound method `self._clock`, defined as `return self.month`), and have
`_record` call it. That is the strategy idea again: the account only knows "something I
can ask for the date", which also makes testing easy (pass `lambda: 1`). A counter on
the bank and an f-string such as `f"ACC-{n:04d}"` give the numbers.
:::

### Milestone 5: transfers that never lose money

Write `Bank.transfer(from_number, to_number, amount)`. If the withdrawal is refused,
nothing at all may change. Record the two sides with the kinds `"transfer out"` and
`"transfer in"`.

:::hint
Order is everything. Look up **both** accounts first (so an unknown number fails before
anything moves), then withdraw from the source; if that raises, the exception leaves
`transfer` before the deposit runs, so nothing has changed. Only a successful
withdrawal is followed by the deposit. Letting `deposit` and `withdraw` take an optional
`kind` argument avoids writing two near-copies of each. Think about what should happen
for a transfer from an account to itself.
:::

### Milestone 6: statements, checks and the simulation

Add `statement()`, `__repr__` for accounts, `Bank.total()` and `Bank.check()`, then
write the year-long simulation.

:::hint
Give `Transaction` a `__str__` that formats one statement line with fixed widths
(`f"{text:<13}"`, `f"{fmt(n):>12}"`, from the f-string formatting you'll meet in
*Strings, files and errors*). `check()` walks each history keeping a running total.
Call `bank.check()` at the end of every simulated month while you develop: if an
invariant ever breaks, you'll know the month in which it happened.
:::

## How to test

Test each class on its own with small numbers you can work out by hand, then the bank as
a whole. These assertions follow the specification; paste them below your classes (but
above the simulation) and run them:

```python
b = Bank("Test")
cur = b.open_current("Ada", overdraft=10000)
sav = b.open_savings("Bo", annual_rate=0.06)
assert cur.number == "ACC-0001" and sav.number == "ACC-0002"
cur.deposit(50000)
cur.withdraw(55000)                       # into the overdraft: allowed
assert cur.balance() == -5000
try:
    cur.withdraw(6000)                    # would be -110.00, beyond the 100.00 limit
    assert False
except InsufficientFunds:
    pass
assert cur.balance() == -5000 and len(cur.history()) == 2, "a refusal changes nothing"
sav.deposit(100000)
b.month_end()
assert sav.balance() == 100500, "6% a year is 0.5% a month: 5.00 on 1,000.00"
assert cur.balance() == -5500, "overdrawn current accounts pay a 5.00 fee"
for _ in range(3):
    sav.withdraw(100)
try:
    sav.withdraw(100)
    assert False
except WithdrawalLimit:
    pass
b.month_end()
sav.withdraw(100)                         # the limit resets each month
assert cur.balance() == -6000, "a second overdrawn month, a second fee"
before = (sav.balance(), cur.balance())
try:
    b.transfer(sav.number, cur.number, 10**9)
    assert False
except InsufficientFunds:
    pass
assert (sav.balance(), cur.balance()) == before, "a failed transfer moves nothing"
b.transfer(sav.number, cur.number, 6000)
assert cur.balance() == 0 and cur.history()[-1].kind == "transfer in"
try:
    b.get("ACC-9999")
    assert False
except UnknownAccount:
    pass
for bad in [0, -5, 10.5]:
    try:
        cur.deposit(bad)
        assert False
    except ValueError:
        pass
assert b.check()
assert fmt(-123456) == "-1,234.56" and fmt(5) == "0.05"
print("all tests passed")
```

Then work through this test plan, which includes the cases that catch the most common
bugs:

| Test | Expected |
|---|---|
| Deposit 0, a negative amount, or 10.5 | `ValueError`, nothing recorded |
| Withdraw more than a plain balance | `InsufficientFunds`, nothing recorded |
| Current account withdraws into its overdraft, exactly to the limit | allowed |
| ... and one cent beyond the limit | refused |
| Month end on an overdrawn current account | one fee of 5.00 |
| Fourth savings withdrawal in a month | `WithdrawalLimit`; after month end, allowed again |
| Refused fourth withdrawal | does **not** count as a withdrawal |
| Savings interest on 1,000.00 at 6% | 5.00 |
| Transfer with insufficient funds | both accounts unchanged, no history entries |
| Transfer to an unknown account | `UnknownAccount`, source unchanged |
| `history()` result modified by the caller | the account's real history unchanged |
| `bank.check()` after every month of the simulation | always `True` |

The row "transfer to an unknown account: source unchanged" catches the classic bug of
withdrawing first and looking up the target second.

## Stretch goals

* **Standing orders.** Let a customer set up a monthly transfer ("500.00 to savings on
  each month end"). Store standing orders as frozen dataclasses on the bank, and decide
  what happens when one fails for lack of money.
* **Real dates.** Replace the month counter with real dates from the standard library's
  `datetime.date`, and compute interest per day (the "actual/365" convention).
* **Save and load.** After *Strings, files and errors*, save the whole bank to a JSON file
  with `dataclasses.asdict` and load it back. Then check that the loaded bank passes
  `check()` and prints identical statements.
* **Loans.** Add a `LoanAccount` that starts negative and is repaid in equal monthly
  instalments. The instalment for a loan of $P$ at monthly rate $r$ over $n$ months is
  $P\,r / (1 - (1 + r)^{-n})$. Print the repayment schedule.
* **Money as a type.** Replace raw cents with the `Money` class from lesson 3, so that
  adding two currencies is impossible, and add a currency to each account.
* **Undo.** Because every change is a transaction, you can reverse one by recording an
  opposite transaction. Add `reverse(transaction)`, and make sure reversing twice is
  refused.

:::challenge Build your own
The same object toolkit models far more than banks. Here are ideas at the edge of what
this module makes possible, each with a lead.

1. **Double-entry bookkeeping.** Real accounting never changes one balance alone: every
   transaction has entries that sum to zero (money leaves one account and enters another).
   *Lead:* read the accounting chapters of Martin Fowler's *Analysis Patterns* (1996),
   which model accounts, entries and transactions as objects. First milestone: a frozen
   `Entry(account, amount)` dataclass and a `JournalTransaction` that refuses to be
   created unless its entries sum to zero; then rebuild this project's transfers on top
   of it and let `check()` verify that the whole bank always sums to zero.
2. **Event sourcing.** This project already stores a complete history; *event sourcing*
   goes one step further and stores **only** the history, computing every balance by
   replaying it. *Lead:* Martin Fowler's article "Event Sourcing" (2005) describes the
   pattern. First milestone: a function `replay(transactions)` that rebuilds an account
   from its history alone, then use it to answer "what was every balance at the end of
   month 6?" without having saved it.
3. **Simulating a bank run.** Economists study why depositors sometimes all rush to
   withdraw at once. *Lead:* the Diamond–Dybvig model (Douglas Diamond and Philip
   Dybvig, "Bank Runs, Deposit Insurance, and Liquidity", 1983), and the Python
   agent-based modelling library *Mesa*, if you work on your own computer. First
   milestone: 100 `Depositor` objects, each with a random "panic threshold", and a `Bank`
   that keeps only 10% of deposits as cash; each month depositors withdraw if they see
   enough others withdrawing; plot the bank's cash over time with matplotlib and find the
   threshold at which a run starts.
4. **Catching fraud in transaction histories.** Banks flag unusual transactions
   automatically. *Lead:* the *PaySim* synthetic mobile-money dataset (Edgar Lopez-Rojas
   and colleagues, 2016), which was itself made by an agent-based simulator much like
   yours. First milestone: generate a few thousand months of histories with your own
   simulator, secretly insert some unusual transactions, and flag any transaction more
   than three standard deviations above that account's average (`statistics.mean` and
   `statistics.stdev`). Measure how many of your planted ones you catch.
5. **Testing invariants with random operations.** Your `check()` method states the
   bank's invariants; *property-based testing* tries thousands of random operation
   sequences to break them. *Lead:* the *Hypothesis* library and its stateful testing
   tool `RuleBasedStateMachine` (on your own computer, with pytest from the module
   *Tools of the trade*). First milestone: without any library, a loop of 10,000 random
   deposits, withdrawals, transfers and month ends with `random.seed(...)`, catching
   `BankError`, and calling `bank.check()` after every step.
:::

## Reference solution

Only open this once you have a working simulator of your own. There are many good
designs; compare the structure rather than the details.

:::solution Show a reference solution
```python
from dataclasses import dataclass


# ---------- money and records ----------

def fmt(cents):
    """Format integer cents as a string like -1,234.56."""
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}{cents // 100:,}.{cents % 100:02d}"


@dataclass(frozen=True)
class Transaction:
    month: int            # simulation month, starting at 1
    kind: str             # "deposit", "withdrawal", "interest", "fee", "transfer in", "transfer out"
    amount: int           # cents; positive = money in, negative = money out
    balance_after: int    # cents
    note: str = ""

    def __post_init__(self):
        if self.amount == 0:
            raise ValueError("a transaction must move some money")

    def __str__(self):
        return (f"{self.month:>3}  {self.kind:<13}{fmt(self.amount):>12}"
                f"{fmt(self.balance_after):>12}  {self.note}")


# ---------- errors ----------

class BankError(Exception):
    """Base class for every error the bank raises on purpose."""

class InsufficientFunds(BankError):
    pass

class WithdrawalLimit(BankError):
    pass

class UnknownAccount(BankError):
    pass


# ---------- accounts ----------

class Account:
    kind = "account"

    def __init__(self, number, owner, clock):
        self.number = number
        self.owner = owner
        self._clock = clock          # a function returning the current month
        self._balance = 0
        self._history = []

    def __repr__(self):
        return f"{type(self).__name__}({self.number!r}, {self.owner!r}, balance={fmt(self._balance)})"

    def balance(self):
        return self._balance

    def history(self):
        return tuple(self._history)

    # the ONLY method that changes the balance
    def _record(self, kind, amount, note=""):
        self._balance += amount
        self._history.append(Transaction(self._clock(), kind, amount, self._balance, note))

    @staticmethod
    def _check_amount(amount):
        if not isinstance(amount, int) or amount <= 0:
            raise ValueError(f"amount must be a positive whole number of cents, got {amount!r}")

    def deposit(self, amount, note="", kind="deposit"):
        self._check_amount(amount)
        self._record(kind, amount, note)

    def withdraw(self, amount, note="", kind="withdrawal"):
        self._check_amount(amount)
        self._check_withdrawal(amount)          # hook: subclasses add rules
        self._record(kind, -amount, note)
        self._after_withdrawal()                # hook

    def _check_withdrawal(self, amount):
        if amount > self._balance:
            raise InsufficientFunds(f"{self.number}: cannot take {fmt(amount)}, balance {fmt(self._balance)}")

    def _after_withdrawal(self):
        pass

    def month_end(self):
        pass

    def statement(self):
        lines = [f"Statement for {self.number} ({self.owner}, {self.kind})",
                 "  m  kind               amount     balance  note"]
        lines += [str(t) for t in self._history]
        lines.append(f"Closing balance: {fmt(self._balance)}")
        return "\n".join(lines)


class CurrentAccount(Account):
    kind = "current"
    FEE = 500                                   # 5.00 a month when overdrawn

    def __init__(self, number, owner, clock, overdraft=0):
        super().__init__(number, owner, clock)
        self.overdraft = overdraft

    def _check_withdrawal(self, amount):
        if self._balance - amount < -self.overdraft:
            raise InsufficientFunds(f"{self.number}: overdraft limit is {fmt(self.overdraft)}")

    def month_end(self):
        if self._balance < 0:
            self._record("fee", -self.FEE, "overdrawn fee")


class SavingsAccount(Account):
    kind = "savings"

    def __init__(self, number, owner, clock, annual_rate, max_withdrawals=3):
        super().__init__(number, owner, clock)
        self.annual_rate = annual_rate
        self.max_withdrawals = max_withdrawals
        self._withdrawals = 0

    def _check_withdrawal(self, amount):
        if self._withdrawals >= self.max_withdrawals:
            raise WithdrawalLimit(f"{self.number}: {self.max_withdrawals} withdrawals a month")
        super()._check_withdrawal(amount)

    def _after_withdrawal(self):
        self._withdrawals += 1

    def month_end(self):
        interest = round(self._balance * self.annual_rate / 12)
        if interest > 0:
            self._record("interest", interest, f"{self.annual_rate:.2%} a year")
        self._withdrawals = 0


# ---------- the bank ----------

class Bank:
    def __init__(self, name):
        self.name = name
        self.month = 1
        self._accounts = {}
        self._next = 1

    def _new_number(self):
        number = f"ACC-{self._next:04d}"
        self._next += 1
        return number

    def _clock(self):
        return self.month

    def open_current(self, owner, overdraft=0):
        acct = CurrentAccount(self._new_number(), owner, self._clock, overdraft)
        self._accounts[acct.number] = acct
        return acct

    def open_savings(self, owner, annual_rate, max_withdrawals=3):
        acct = SavingsAccount(self._new_number(), owner, self._clock, annual_rate, max_withdrawals)
        self._accounts[acct.number] = acct
        return acct

    def get(self, number):
        try:
            return self._accounts[number]
        except KeyError:
            raise UnknownAccount(number) from None

    def transfer(self, from_number, to_number, amount, note=""):
        source, target = self.get(from_number), self.get(to_number)
        if source is target:
            raise ValueError("cannot transfer to the same account")
        source.withdraw(amount, note or f"to {to_number}", kind="transfer out")
        # withdraw raised if it was refused, so the deposit below is safe
        target.deposit(amount, note or f"from {from_number}", kind="transfer in")

    def month_end(self):
        for acct in self._accounts.values():
            acct.month_end()
        self.month += 1

    def total(self):
        return sum(a.balance() for a in self._accounts.values())

    def accounts(self):
        return list(self._accounts.values())

    def check(self):
        """Every balance equals the sum of its history, and each balance_after is right."""
        for a in self._accounts.values():
            running = 0
            for t in a.history():
                running += t.amount
                assert t.balance_after == running, f"{a.number}: bad running balance"
            assert running == a.balance(), f"{a.number}: balance disagrees with history"
        return True


# ---------- a year of simulation ----------

bank = Bank("Thuwal Savings & Loan")
ada = bank.open_current("Ada", overdraft=20000)          # may go 200.00 below zero
ada_saver = bank.open_savings("Ada", annual_rate=0.06)
bo = bank.open_current("Bo", overdraft=50000)            # may go 500.00 below zero

for month in range(1, 13):
    ada.deposit(300000, "salary")
    ada.withdraw(150000, "rent")
    bank.transfer(ada.number, ada_saver.number, 50000, "monthly saving")
    bo.deposit(180000, "salary")
    try:
        bo.withdraw(185000, "spending")
    except BankError as e:
        print(f"month {month}: refused: {e}")
    bank.month_end()

print(ada_saver.statement())
print()
for a in bank.accounts():
    print(repr(a))
print("bank holds", fmt(bank.total()), "| consistent:", bank.check())
```

How it fits together:

* **One door for the state.** `Account._record` is the only code that changes
  `_balance`, and it always appends a matching `Transaction`, so `Bank.check()` can never
  fail unless that method is wrong.
* **Template method and hooks.** `Account.withdraw` fixes the sequence (check the amount,
  check the rules, record, update counters) and calls `_check_withdrawal` and
  `_after_withdrawal`, which the subclasses override. A refused savings withdrawal raises
  inside `_check_withdrawal`, before `_after_withdrawal`, so it doesn't use up one of the
  month's three.
* **Polymorphism at month end.** `Bank.month_end` calls `acct.month_end()` on every
  account without checking types; savings accounts add interest, current accounts charge
  fees, and a plain `Account` does nothing.
* **Composition for the clock.** Each account holds a function that returns the current
  month, so it never needs a reference to the whole bank.
* **Values and things.** Transactions are frozen dataclasses (values that never change);
  accounts and the bank are ordinary classes (things whose state changes under rules).
* **Atomic transfers.** Both accounts are looked up first; the withdrawal comes before
  the deposit, so any refusal raises before anything has changed.
* `raise UnknownAccount(number) from None` hides the internal `KeyError` from the
  error report, so the user sees only the bank's own error.
:::
