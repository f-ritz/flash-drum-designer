# Flash Drum Designer 3
[Windows x64 downloads](https://github.com/f-ritz/flash-drum-designer/releases/latest)

Use the main window for preliminary horizontal or vertical vessel sizing from simulator outlets. Enter both mass rates and densities, choose a capacity factor, select liquid depth and extra surge seconds, then calculate and export PDF. The pressure table uses the vertical mesh-pad basis through 105 bar gauge. Confirm applicability for other geometries or supply manual K. Service and mesh corrections still apply. Vessel estimates exclude heads and nozzle layout.

Choose **Simulation and textbook examples** for independent calculations. Start with the benzene and toluene demo and press **Solve flash**. The feed grid accepts kmol/h, molecular weight in kg/kmol, Antoine A/B/C (log10 mmHg, °C), constant Cp and heat of vaporization, critical properties and acentric factor. Search offline by name, CAS or formula. The chemicals database supplies identity and molecular weight. Complete and check property data and valid ranges independently. Its attribution and license are stored in the SQLite attribution table.

- Fixed K accepts supplied vapor/liquid ratios. Three phases requires additional second/first liquid ratios at the specified conditions. This is a constrained balance with assumed partition ratios, without phase stability prediction. Combined liquid volumes support preliminary holdup only.
- Raoult, binary Wilson, NRTL and UNIQUAC, and PR and SRK with zero binary interaction parameters support TP and temperature searches. Check near-critical states separately. Constant Cp and latent heat omit mixing, pressure and departure enthalpy. Feed quality is specified. Adiabatic and valve calculations conserve this approximate enthalpy. Use a negative duty for cooling.
- Vessel studies use simulation flows and user densities with main-window sizing settings. Existing vessel checks use a Stokes estimate only below Reynolds number one.
- Sensitivity plots use absolute pressure and kelvin. Binary curves show bubble and dew temperatures. The train sends each flash liquid onward, withdraws vapor and returns a specified final stream fraction to the inlet. Pressure changes omit pump work. Save simulation inputs as JSON. Main-window sizing settings are separate.
- Wankat, Separation Process Engineering, 3rd ed., chapter 2. Example 2-1 uses local equilibrium interpolation, 2-2 uses chart ratios, 2-3 checks only the published methane balance, and 2-4 checks vapor area with supplied K. The printed 16.047 ft² implies about 4.52 ft, inconsistent with the printed 4.01 ft. Smith, Van Ness et al., Introduction to Chemical Engineering Thermodynamics, 8th ed., Example 13.8 uses published saturation pressures.

For screening and instruction. Independently verify data and performance before engineering use.

Build with Python 3.12, install requirements.txt, run python build_catalog.py, python -m pytest and python app.py. See .github/workflows/windows.yml for packaging.
