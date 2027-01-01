"""a copy of a GDS file without some layers: klayout -b -r cells/wires.py -rd input=a.gds -rd output=b.gds -rd layers=8/29,10/29"""
import pya
l = pya.Layout(); l.read(input)
for li in l.layer_indexes():
    i = l.get_info(li)
    if f'{i.layer}/{i.datatype}' in layers.split(','): l.delete_layer(li)
l.write(output)
