"""for test/fill.py: a chip of 900 x 900 um, a seal ring and blocks inside it: klayout -b -r fill_chip.py -rd block=<gds> -rd cell=<cell> -rd out=<gds>
IHP's density deck takes the boundaries of blocks (189/0) for the chip, so the blocks lose theirs."""
import pya
l = pya.Layout(); l.read(block); c = l.create_cell('chip'); l.clear_layer(l.layer(189, 0)); u = lambda v: round(v / l.dbu); edge = pya.Region(pya.Box(0, 0, u(900), u(900)))
c.shapes(l.layer(39, 0)).insert(edge.sized(-u(10)) - edge.sized(-u(14.2)))            # EdgeSeal as a ring
c.shapes(l.layer(9, 0)).insert(edge.sized(-u(3)) - edge.sized(-u(7.2)))              # Passiv around it
c.shapes(l.layer(39, 4)).insert(edge)                                                # the edge of the chip, for the density rules
c.shapes(l.layer(160, 0)).insert(pya.Box(u(40), u(40), u(90), u(90)))                # no metal fill here
b = l.cell(cell); c.insert(pya.CellInstArray(b.cell_index(), pya.Trans(u(150) - b.bbox().left, u(150) - b.bbox().bottom), pya.Vector(u(60), 0), pya.Vector(0, u(60)), 10, 10)); l.write(out)
