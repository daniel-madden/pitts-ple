# Independent balances
tests/support/oracles.py reads the current CSV using DictReader and exact rational inputs. The script uses separate scalar formulas. The grader checks residuals with relative tolerance 1e-9 and absolute 1e-10, with exact comparisons for discrete choices, units and feasibility.

* Structural — moment balance about left support, 48 EI δ = PL³ after converting mm and MN, capacity times utilization equals demand, mass divided by density equals volume.
* Civil — mean end area times length, discharge divided by wet area equals velocity, double side gap plus machine equals bay, surcharge equals total minus subtotal.
* Electrical — summed resistor drops equal supply, round trip resistance from drop/current, active plus disconnected demand equals installed, rating is sufficient and one size down is insufficient.
* Mechanical — heat per area equals UΔT, hydrostatic pressure per depth equals density times gravity, two radial gaps close the bore, purchased energy times efficiency equals useful output.
* Plant — price times energy equals cents billed. Support feasibility is independent of cost.

Test controls corrupt each dimension separately. The hand example doubles load at fixed span and lever arm and checks proportional reactions. Reordering documents leaves that result unchanged. Controls exercise the grader, not model reasoning. These idealized exercises do not establish design or code compliance.
