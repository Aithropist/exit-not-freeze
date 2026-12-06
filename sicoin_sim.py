"""
Sicoin issuance model (Exit, Not Freeze, draft v0.6)
Author: Aithropist by Strategicist. License: CC BY 4.0.

Deterministic model of SIC supply under the rules in the technical annex:
- Genesis January 2027, two-year migration window (closes January 2029).
- Block subsidy: 3.125 SIC per block, halving in step with Bitcoin
  (first halving ~April 2028, then every four years). Always paid,
  not drawn from the reserve.
- Burn-minted SIC (B) = BTC burned during the window, 1:1 (mint fee ignored).
- Recycled reserve fixed at window close:
      R0 = min(21,000,000 - B - S_sub, B)
  where S_sub is the whole subsidy schedule.
- Yearly recycled release:
      recycled_t = min(0.04 * R_t, max(0, 0.02 * S_t - subsidy_t))
- Fees are excluded. 52,560 blocks per year.

Nothing here models price, liquidity or ownership concentration:
those depend on demand that cannot be known before launch.

Usage: python3 sicoin_sim.py
"""

BLOCKS_PER_YEAR = 52_560
BTC_SUPPLY_AT_CLOSE = 20_200_000
CAP = 21_000_000


def subsidy_per_block(years_since_genesis: float) -> float:
    t = 2027 + years_since_genesis
    if t < 2028.3:
        return 3.125
    return 3.125 / 2 ** (int((t - 2028.3) // 4) + 1)


def yearly_subsidy(year_index: int, steps: int = 20) -> float:
    return sum(subsidy_per_block(year_index + i / steps) for i in range(steps)) / steps * BLOCKS_PER_YEAR


SUBSIDY_TOTAL = sum(yearly_subsidy(y) for y in range(400))
WINDOW_SUBSIDY = yearly_subsidy(0) + yearly_subsidy(1)


def run(migration_share: float, years: int = 400):
    """Return a list of yearly records from the window's close onward."""
    burned = migration_share * BTC_SUPPLY_AT_CLOSE
    reserve = max(0.0, min(CAP - burned - SUBSIDY_TOTAL, burned))
    reserve0 = reserve
    supply = burned + WINDOW_SUBSIDY
    out = []
    for y in range(2, years):
        sub = yearly_subsidy(y)
        rec = min(0.04 * reserve, max(0.0, 0.02 * supply - sub), reserve)
        reserve -= rec
        issued = sub + rec
        out.append({
            "year": 2027 + y,
            "supply_start": supply,
            "inflation_pct": 100 * issued / supply,
            "reward_per_block": issued / BLOCKS_PER_YEAR,
            "btc_subsidy_per_block": subsidy_per_block(y + 0.5),
            "migrant_share_pct": 100 * burned / supply,
            "reserve_left": reserve,
        })
        supply += issued
    return burned, reserve0, supply, out


if __name__ == "__main__":
    print(f"Subsidy schedule total: {SUBSIDY_TOTAL:,.0f} SIC; during the window: {WINDOW_SUBSIDY:,.0f}")
    for share in (0.01, 0.05, 0.10, 0.25, 0.50, 0.90):
        burned, r0, final, rows = run(share)
        peak = max(r["inflation_pct"] for r in rows)
        by_year = {r["year"]: r for r in rows}
        cross = next((r["year"] for r in rows if r["migrant_share_pct"] < 50), None)
        print(f"\n{share:.0%} migrate: burned {burned/1e6:.2f}M, reserve {r0/1e6:.2f}M, "
              f"final supply {final/1e6:.2f}M, migrants long-run {100*burned/final:.0f}%, "
              f"peak inflation {peak:.1f}%, migrants below half from {cross}")
        for yr in (2032, 2040, 2048):
            r = by_year[yr]
            print(f"  {yr}: reward {r['reward_per_block']:.2f} SIC/block vs BTC {r['btc_subsidy_per_block']:.3f}; "
                  f"inflation {r['inflation_pct']:.2f}%; supply {r['supply_start']/1e6:.2f}M")
