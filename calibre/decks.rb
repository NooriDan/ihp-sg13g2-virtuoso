# Read by convert.rb for the DRC decks: what IHP's antenna, density and maximal decks ask for beyond the main deck.
#   conditions   "if area(a) / area(chip) < 0.35 then report": the comparison is noted and becomes part of the next report
#   nets         ratios of areas on a net, added up from metal to metal while the connections grow
#   windows      density in a window that moves over the chip
#   ext_...      the operations IHP's maximal deck defines for itself on top of KLayout's
require 'digest'
# Text of IHP that is not executed but replaced: [what to find, what to put there]. The text found goes into a check sum (config/calibre.toml), so
# that a change by IHP stops the conversion instead of being replaced unread.
def helper(name); /^def #{name}\b.*?^end\n/m; end
CLASSES = /^class DRC::\w+\n.*?^end\n/m
REPLACED = {
  'density.drc' => [
    [CLASSES, ''],
    [helper('output_local_density_violations'), "def output_local_density_violations(_c, _l, rule, text, windows, *); windows.output(rule, text); end\n"],
    [helper('output_global_density_violation'), "def output_global_density_violation(_c, _l, rule, text, box, *); box.output(rule, text); end\n"],
    [helper('log_layer_density'), "def log_layer_density(*); end\n"],
    # which layer is the chip depends on what is drawn: all three cases go into one layer
    [/^if prboundary_count > 0\n.*?^end\n/m, "chip_for_density = first_drawn(prboundary_drw, edgeseal_bound, CHIP); chip_source = ''; chip_area = chip_for_density.area\n"],
    [/\[(\w+)\.abs, (\w+)\.abs\]\.max/, '\1.larger(\2)'],
    [/ by #\{format_percent\(area_delta_ratio\)\}%/, ' by more than 1 %'],
    [/^if chip_area < extent_area \* 0\.99\n.*?^end\n/m, '']],              # a remark in the log, no rule
  'sg13g2_maximal.drc' => [[CLASSES, ''], [/^class (?:AbuttingEdges|IntersectingEdge\w+) < .*?^end\n/m, '']] }
def replace_helpers(text, file, sum)
  found = (REPLACED[File.basename(file)] || []).map do |pattern, new|
    hits = []; text = text.gsub(pattern) { m = $~; hits << m[0]; new.gsub(/\\(\d)/) { m[$1.to_i] } }
    raise "#{file}: nothing found for #{pattern.source[0, 60]}" if hits.empty?
    hits.join
  end.join
  now = found.empty? ? '' : Digest::SHA256.hexdigest(found)[0, 12]
  raise "#{file}: the helpers that decks.rb replaces have the check sum #{now}, known is '#{sum}': compare them, then note the new sum" unless now == sum.to_s
  text
end

# ---- conditions. $when holds, for each comparison made since the last report, a layer that covers the chip where the comparison is true
$when = []
class Amount                                                      # an area or a number of shapes, known only when Calibre runs
  attr_reader :expr, :deps
  def initialize(expr, deps); @expr = expr; @deps = deps; end
  def with(op, o)
    return Amount.new("(#{expr} #{op} #{deps[0].fmt(o)})", deps) if o.is_a?(Numeric)
    Amount.new("(#{expr} #{op} #{o.expr.gsub(/%(\d)/) { "%#{$1.to_i + deps.size}" }})", deps + o.deps)
  end
  %w[+ - * /].each { |op| define_method(op) { |o| with(op, o) } }
  def larger(o); d = with('-', o); Amount.new("MAX(#{d.expr[1..-2].sub(' - ', ', ')})", d.deps); end
  def abs; Amount.new("MAX(#{expr}, 0 - #{expr})", deps); end   # there is no ABS
  def zero?; false; end
  def to_s; '?'; end                                              # in the text of a rule
  def coerce(o); [o, 0]; end                                      # for the sums and texts of the log
  def to_f; 0.0; end
  def compare(op, v)
    return false if op == '>' && v >= 1_000_000                   # "large chip": tiling, of no meaning here
    u = deps.uniq; e = expr.gsub(/%(\d)/) { "%#{u.index(deps[$1.to_i - 1]) + 1}" }
    $when << u[0].poly("DENSITY #{u.each_index.map { |i| "%#{i + 1}" }.join(' ')} #{op} #{u[0].fmt(v)} INSIDE OF EXTENT [#{e}]", *u); true
  end
  %w[< > <= >=].each { |op| define_method(op) { |v| compare(op, v) } }
end
class Count < Amount
  def to_s; 'more than one'; end
  def compare(op, v)
    raise "number of shapes #{op} #{v}" unless op == '>'
    $when << deps[0].poly("(EXTENT) INTERACT %1 > #{v}", deps[0]); true
  end
end
Box = Struct.new(:layer) do                                        # its size is asked for by the log only
  def width; 0.0; end
  def height; 0.0; end
  def output(*a); layer.output(*a); end
end
class Layer
  def area; Amount.new('AREA(%1)', [self]); end
  def count; Count.new('', [self]); end
  def bbox; Box.new(poly('EXTENT %1', self)); end
  def output(name, text = '')
    l = $when.reduce(self) { |x, c| raise "#{name}: condition on a #{kind} layer" unless kind == :poly; x.poly('%1 AND %2', x, c) }; $when = []
    $rules << [name, text.gsub(/\s+/, ' ').strip, l]
  end
end
class Deck
  # The box around everything drawn, with the points of texts, as KLayout sees it. Calibre's EXTENT alone sees only the layers its rules use, and a
  # text has to be a square of 0.01 um to count: the shapes grow by the same half square, and the box shrinks again.
  def extent(*)
    return @extent if @extent
    @drawn ||= {}; all = @drawn[:all] ||= Layer.make(:drawn, ['any_layer', '>= 0', '>= 0']).tap { |y| y.name = y.expr[0]; y.instance_variable_set(:@kind, :poly) }
    @labels_ ||= {}; @labels_[['>= 0', '>= 0']] ||= Layer.make(:text, ['any_text', ''])
    points = all.poly('EXPAND TEXT "?" any_text BY 0.01'); @extent = all.poly('SIZE (EXTENT ((SIZE (EXTENT %1) BY 0.005) OR %2)) BY -0.005', all, points)
  end
  def first_drawn(*l)
    seen = nil
    l.reduce(nil) { |sum, x| y = seen ? x.poly('%1 NOT ((EXTENT) INTERACT %2)', x, seen) : x; seen = seen ? seen.join(x) : x; sum ? sum.join(y) : y }
  end
end

# ---- nets. The connections count that were made before the operation: `net` is their number, and convert.rb writes the statements in this order
class Layer
  def at_net(n); raise "#{expr}: the same operation at two states of the nets" if net && net != n; @net = n; self; end
end
class NetValues                                                   # for each shape of a layer: values by name, as evaluate_nets of KLayout makes them
  Term = Struct.new(:layer, :net)                                 # area of a layer on the net of the shape / area of the shapes on it, at a state of the nets
  Flag = Struct.new(:layer, :limit, :net, :yes) { def ==(o); Flag.new(layer, limit, net, o == 1 ? yes : !yes); end }
  Limit = Struct.new(:terms, :limit)
  class Terms < Array
    def +(o); Terms.new(to_a + o.to_a); end
    def >=(v); Limit.new(self, v); end
  end
  attr_reader :values, :base
  def initialize(base, values); @base = base; @values = values; end
  def +(o); raise 'values of two layers' unless base.equal?(o.base); NetValues.new(base, values.merge(o.values)); end
  def merged_props; self; end
  def forget; end
  def value(n); values.fetch(n); end
  def put(n, v); values[n] = v; end
  def evaluate(text, _vars, _keep); instance_eval(text); self; end
  # "a && b", each about one value
  def selected_if(text)
    flag, limit = text.sub(/\A\((.*)\)\z/, '\1').split('&&').map { |t| instance_eval(t) }
    raise "condition on nets: #{text}" unless flag.is_a?(Flag) && limit.is_a?(Limit)
    b = base; last = limit.terms[-1]; sum = nil
    ratio = ->(op, t, before) { b.poly("NET AREA RATIO %2 %1 #{op} ACCUMULATE#{before ? ' %3' : ''} [AREA(%2) / AREA(%1)]", b, *[t.layer, before].compact).at_net(t.net) }
    limit.terms[0..-2].each { |t| sum = ratio.('>= 0', t, sum) }
    has = b.poly("NET AREA RATIO %1 %2 > #{b.fmt(flag.limit)} [AREA(%2)]", b, flag.layer).at_net(flag.net)
    b.poly(flag.yes ? '%1 AND %2' : '%1 NOT %2', ratio.(">= #{b.fmt(limit.limit)}", last, sum), has)
  end
end
class Deck
  def antenna_check(gate, metal, ratio, *more)
    raise 'antenna_check with diodes' if more.any?
    metal.poly("NET AREA RATIO %1 %2 > #{gate.fmt(ratio)} [AREA(%1) / AREA(%2)]", metal, gate).at_net($connect.uniq.size)
  end
  def evaluate_nets(base, others, text)
    name, l, limit = text.match(/\Aput\('(\w+)', area\((\w+)\)(?: \/ area| > ([\d.]+) \? 1 : 0)\)\z/)&.captures
    raise "evaluate_nets: #{text}" unless name && others.key?(l)
    n = $connect.uniq.size
    NetValues.new(base, name => limit ? NetValues::Flag.new(others[l], limit.to_f, n, true) : NetValues::Terms.new([NetValues::Term.new(others[l], n)]))
  end
end

# ---- windows
Size = Struct.new(:x, :y)
class Deck
  def tile_size(x, y = x); Size.new(x, y); end
  def tile_step(x, y = x); Size.new(x, y); end
  def tile_boundary(l); l; end
end
class Layer
  # IHP's helper of this name: windows from the lower left corner of the chip, one more row and column that end at the upper and right edge, and only
  # windows that lie inside the chip; so a chip smaller than the window has none. The limits belong to the range.
  def with_density_backup(range, size, step, _boundary, box)
    raise 'window or step not square' unless size.x == size.y && step.x == step.y
    lim = [range.begin > 0 ? ">= #{fmt(range.begin)}" : nil, range.end < 1 ? "<= #{fmt(range.end)}" : nil].compact.join(' ')
    chip = poly("RECTANGLE %1 >= #{fmt(size.x)} BY >= #{fmt(size.x)}", box.layer)
    poly("DENSITY %1 #{lim} WINDOW #{fmt(size.x)} STEP #{fmt(step.x)} INSIDE OF LAYER %2 BACKUP", self, chip)
  end
end

# ---- the maximal deck
[Integer, Float].each { |c| c.class_eval { def dbu; to_f * 0.001; end } }      # KLayout defines it for these two, and asks the layout
class Deck
  Test = Struct.new(:kind, :layer, :opts, :limit) do
    def !; Test.new(:"not_#{kind}", layer, opts, limit); end
    def -(o); raise "- #{o.kind}" unless kind == :primary && o.kind == :secondary; Test.new(:outside_part, o.layer); end
    def <(v); Test.new(kind, layer, opts, v); end
  end
  alias plain_polygons polygons
  def polygons(l, d = 0); l.is_a?(String) ? plain_polygons(*l.split('/').map(&:to_i)) : plain_polygons(l, d); end
  alias plain_labels labels
  def labels(l, d = 0); l.is_a?(String) ? plain_labels(*l.split('/').map(&:to_i)) : plain_labels(l, d); end
  def acute_limit; Opt.new(:acute); end
  def rectangles; Test.new(:rectangles); end
  def primary; Test.new(:primary); end
  def secondary(l); Test.new(:secondary, l); end
  def enclosed(l, *o); Test.new(:enclosed, l, o); end
  def if_any(*t); t; end
  %i[whole_edges one_side_allowed two_opposite_sides_allowed].each { |m| define_method(m) { Opt.new(m) } }
end
class Layer
  def merge(*); self; end
  def not_inside(o); hier('NOT INSIDE', o); end
  def ext_and(o); self.and(o); end
  def ext_or(*o); o.reduce(self) { |x, y| x.join(y) }; end
  def ext_not(o); poly('%1 NOT %2', self, o); end
  def limits(c); c.map { |op, v| raise "limit #{op}" unless %w[< > <= >= ==].include?(op); " #{op} #{fmt(v)}" }.join; end
  def ext_with_area(c); poly("AREA %1#{limits(c)}", self); end
  def ext_with_length(c); edge("LENGTH %1#{limits(c)}", self); end
  # ext_width and its relatives name what counts where two edges meet, as Calibre does: shapes that touch in a point, edges that meet at an angle
  def measure(op, o, v, metric: nil, consider_intersecting_edges: true, consider_touch_points: true, consider_overlaps_as_errors: false,
              ignore_non_axis_aligned_edges: false, min_angle: 0, max_angle: 90, include_min_angle: true, include_max_angle: false, polygon_output: false)
    s = +''
    if consider_intersecting_edges
      s << ' ABUT'
      s << (min_angle == max_angle ? " == #{min_angle}" : (min_angle.zero? && include_min_angle ? '' : " >#{'=' if include_min_angle} #{min_angle}") + " <#{'=' if include_max_angle && max_angle < 180} #{max_angle}")
    end
    s << ' SINGULAR' if consider_touch_points
    s << ' OVERLAP' if consider_overlaps_as_errors
    s << ' OPPOSITE' if metric&.kind == :projection
    # KLayout applies the largest angle to all pairs of edges, Calibre's ABUT only to edges that meet; the others are measured below 90 degrees
    s << {0 => ' PARALLEL ONLY', 90 => '', 180 => ' PERPENDICULAR ALSO OBTUSE ALSO'}.fetch(max_angle)
    # IHP's helper applies this one only to edges that meet, or if neither edges that meet nor points count
    raise 'ignore_non_axis_aligned_edges' if ignore_non_axis_aligned_edges && (consider_intersecting_edges || !consider_touch_points)
    e = o ? "#{op} %1 %2 < #{fmt(v)}#{s}" : "#{op} %1 < #{fmt(v)}#{s}"
    polygon_output ? poly(e + ' REGION', *[self, o].compact) : err(e, *[self, o].compact)
  end
  def ext_width(v, **k); measure('INT', nil, v, **k); end
  def ext_space(v, **k); measure('EXT', nil, v, **k); end
  def ext_separation(o, v, **k); measure('EXT', o, v, **k); end
  def ext_enclosed(o, v, **k); measure('ENC', o, v, **k, metric: Opt.new(:projection)); end          # IHP's helper always measures by projection
  def ext_overlap(o, v, metric: nil, **k); edge? && o.kind == :poly ? measure('INT', o, v, **k) : raise('ext_overlap of polygons'); end      # and this one never
  def ext_interacting(o, inverted: false); hier(inverted ? 'NOT INTERACT' : 'INTERACT', o); end
  def ext_overlapping(o); poly('%1 CUT (%2 NOT INSIDE %1)', self, o); end
  def ext_covering(o); hier('ENCLOSE', o); end
  def ext_outside(o); hier('OUTSIDE', o); end
  def ext_touching(o); hier('TOUCH', o); end
  def ext_extents; extents; end
  def ext_extended(out, inside); poly("EXPAND EDGE %1 INSIDE BY #{fmt(inside)} OUTSIDE BY #{fmt(out)}", self); end
  def ext_coincident_part(o, outside: false); outside ? edge('%1 COINCIDENT OUTSIDE EDGE %2', self, o) : raise('ext_coincident_part'); end
  def ext_coincident_edges(o, outside: false, consider_touch_points: false); outside ? edge('%1 TOUCH OUTSIDE EDGE %2', self, o) : raise('ext_coincident_edges'); end
  def ext_with_coincident_edges(e); poly('%1 WITH EDGE (%1 COINCIDENT EDGE %2)', self, e); end
  def ext_interacting_with_text(t, name); poly("%1 WITH TEXT \"#{name.gsub('*', '?')}\" #{t.expr[0]} CASE SENSITIVE", self); end
  def ext_rectangles(axis = false, box = false, a = nil, b = nil, ratio = nil, inverted: false)
    raise 'ext_rectangles' if box || ratio || (a && (a != b || a.size > 1))
    poly("#{'NOT ' if inverted}RECTANGLE %1#{" == #{fmt(a[0][1])} BY == #{fmt(a[0][1])}" if a}#{' ORTHOGONAL ONLY' if axis}", self)
  end
  def ext_enlarge_inside(o, d, step)                             # as many whole steps as IHP's helper takes, which can go beyond d
    n = (d / step + 0.5).to_i; raise 'ext_enlarge_inside: rest' if d - n * step > 0.001
    poly("SIZE %1 BY #{fmt(n * step)} INSIDE OF %2 STEP #{fmt(step)}", self, o)
  end
  # contacts and vias with end caps: a rectangle must lie in the metal, and two opposite sides must keep the distance of the end cap
  def drc(tests)
    bad = tests.flatten.map do |t|
      case t.kind
      when :not_rectangles then poly('NOT RECTANGLE %1 ORTHOGONAL ONLY', self)
      when :outside_part then poly('%1 NOT INSIDE %2', self, t.layer)
      when :enclosed
        k = t.opts.map(&:kind)
        if k.empty? then poly("%1 WITH EDGE (ENC [%1] %2 < #{fmt(t.limit)} ABUT < 90 SINGULAR)", self, t.layer)
        elsif k == %i[projection whole_edges one_side_allowed two_opposite_sides_allowed]
          poly("RECTANGLE ENCLOSURE %1 %2 ABUT < 90 SINGULAR GOOD #{fmt(t.limit)} 0 #{fmt(t.limit)} 0", self, t.layer)      # the sides in turn
        else raise "enclosed with #{k}"
        end
      else raise "test #{t.kind}"
      end
    end
    bad.reduce { |x, y| x.join(y) }
  end
end
