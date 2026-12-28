"""MAIN's CAT ports (found by sending "FA;ID;" to every SCI channel: the two
that answer FA007000000;ID0840;).  Baud rates are as MAIN programs them."""
CAT_PORTS = {'CAT1': 3, 'CAT2': 0}      # SCI channel; CAT1 runs at 38400, CAT2 at 4800
