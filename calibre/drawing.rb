# klayout -b -r calibre/drawing.rb -rd list=.. -rd top=.. -rd out=..: a GDS file from lines "box layer datatype x1 y1 x2 y2" and "text layer datatype x y name" in um
y = RBA::Layout.new; y.dbu = 0.001; c = y.create_cell($top)
File.readlines($list).map(&:split).each do |k, l, d, *v|
  s = c.shapes(y.layer(l.to_i, d.to_i))
  if k == 'box' then s.insert(RBA::DBox.new(*v.map(&:to_f))) else s.insert(RBA::DText.new(v[2], v[0].to_f, v[1].to_f)) end
end
y.write($out)
