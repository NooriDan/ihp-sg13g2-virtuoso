# klayout -b -r calibre/patterns.rb -rd deck=<IHP's .drc file> -rd out=<patterns.gds> [-rd table=<config/drc_patterns.txt>]
# With a table: the layouts written there. Without:
# One layout with, on every layer IHP's deck knows: a shape off the grid, an acute corner and an edge at an odd angle. IHP's own test layouts break
# the grid and angle rules on a few layers only.
names = {}
rd = ->(f) { File.read(f, encoding: 'UTF-8').lines.each { |l| l =~ /^\s*# %include\s+(\S+)/ ? rd.(File.join(File.dirname(f), $1)) : (l =~ /^(\w+)\s*=\s*(?:get_polygons\(|source\.polygons\(")(\d+)[,\/]\s*(\d+)"?\)/ && names[[$2.to_i, $3.to_i]] ||= $1) } }
rd.($deck)
ly = RBA::Layout.new; ly.dbu = 0.001; top = ly.create_cell('patterns')
if $table
  layer = names.invert; lines = File.readlines($table).map(&:strip).reject { |l| l.empty? || l.start_with?('#') }
  lines.each_with_index do |l, i|
    l.split(':', 2)[1].split(',').each do |part|
      n, *v = part.split; poly = n == 'poly'; n = v.shift if poly; raise "#{l}: layer #{n}" unless layer[n] && v.size % (poly ? 2 : 4) == 0
      v = v.map(&:to_f); at = [200.0 * (i % 10), 200.0 * (i / 10)]; to = top.shapes(ly.layer(*layer[n]))
      poly ? to.insert(RBA::DPolygon.new(v.each_slice(2).map { |q| RBA::DPoint.new(*q) }).moved(*at)) : v.each_slice(4) { |b| to.insert(RBA::DBox.new(*b).moved(*at)) }
    end
  end
  names = {}
end
names.keys.sort.each_with_index do |(l, d), i|
  s = top.shapes(ly.layer(l, d)); x = 100_000 * (i % 20); y = 100_000 * (i / 20)
  s.insert(RBA::Box.new(x + 1, y, x + 5000, y + 5000))                                                           # left edge 1 nm off the grid
  s.insert(RBA::Polygon.new([[0, 0], [0, 5000], [10_000, 0]].map { |a, b| RBA::Point.new(x + 20_000 + a, y + b) }))   # corner of 27 degrees
  s.insert(RBA::Polygon.new([[0, 0], [0, 10_000], [10_000, 14_000], [10_000, 0]].map { |a, b| RBA::Point.new(x + 50_000 + a, y + b) }))   # edge at 22 degrees
end
ly.write($out)
