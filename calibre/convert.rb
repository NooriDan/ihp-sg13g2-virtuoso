# klayout -b -r calibre/convert.rb -rd deck=<IHP's .drc file> -rd out=<rules.svrf> -rd switches=a=b,c=d [-rd sum=<check sum of replaced helpers>]
#
# Makes a Calibre rule file out of IHP's KLayout DRC deck, without a table of rules: the deck is executed, but its layers are recorders. Every
# operation notes the Calibre statement that does the same, so loops, switches and the rule values from IHP's JSON file work as in KLayout.
# An operation the recorder does not know stops the conversion.
require 'json'
class Numeric
  def um; to_f; end
  def nm; to_f / 1000; end
  def um2; to_f; end
end
Opt = Struct.new(:kind, :a, :b)
class Layer
  BOTH = "%1\n%2"                                                # two sets of errors, kept as two statements
  attr_reader :kind, :expr, :deps, :id, :tested
  attr_accessor :name, :net
  @@all = []; @@memo = {}
  def self.all; @@all; end
  # kind: poly, edge, err (error edge pairs), text; the same expression is the same layer
  def self.make(kind, expr, *deps)
    key = [kind, expr, deps.map(&:id)]; @@memo[key] ||= new(kind, expr, deps)
  end
  def initialize(kind, expr, deps); @kind = kind; @expr = expr; @deps = deps; @id = @@all.size; @@all << self; end
  # %1 %2 ... in an expression stand for the layers it is made of
  def poly(e, *d); Layer.make(:poly, e, *d); end
  def edge(e, *d); Layer.make(:edge, e, *d); end
  def err(e, *d); Layer.make(:err, e, *d); end
  def edge?; @kind == :edge; end
  def text; expr.dig(1); end
  def fmt(v); s = format('%.5f', v).sub(/0+$/, '').sub(/\.$/, ''); s == '-0' ? '0' : s; end
  def range(a, b, eq = true)                                     # constraint a <= x < b
    r = ''; r += " >#{eq ? '=' : ''} #{fmt(a)}" if a; r += " < #{fmt(b)}" if b; r
  end
  # ---- polygons
  def and(o)
    return edge('%1 COINCIDENT EDGE %2', self, o) if edge? && o.edge?
    return edge('(%1 INSIDE EDGE %2) OR EDGE (%1 COINCIDENT EDGE %2)', self, o) if edge?        # KLayout counts the border as inside
    poly('%1 AND %2', self, o)
  end
  def not(o)
    return edge(o.edge? ? '%1 NOT COINCIDENT EDGE %2' : '(%1 OUTSIDE EDGE %2) NOT COINCIDENT EDGE %2', self, o) if edge?
    o.tested ? poly('(%1 NOT %2) AND ((EXTENT) INTERACT %2)', self, o) : poly('%1 NOT %2', self, o)
  end
  def join(o)
    return Layer.make(:err, BOTH, self, o) if kind == :err || o.kind == :err
    edge? ? edge('%1 OR EDGE %2', self, o) : poly('%1 OR %2', self, o)
  end
  alias | join
  alias + join
  alias & and
  alias - not
  def sized(d, *opt)
    return self if d == 0
    poly("SIZE %1 BY #{fmt(d)}" + (opt.any? { |o| o.kind == :octagon } ? ' TRUNCATE 1' : ''), self)
  end
  def merged(*); self; end
  def middle(*); Middle.new(self); end
  def holes; poly('HOLES %1', self); end
  def with_holes; poly('DONUT %1', self); end
  def without_holes; poly('NOT DONUT %1', self); end
  def extents; poly('EXTENTS %1', self); end
  def hier(op, o, *n)                                            # selection by the relation to another layer
    lo, hi = n
    c = lo.nil? ? '' : hi.nil? ? " >= #{lo}" : lo == hi ? " == #{lo}" : " >= #{lo} <= #{hi}"
    if o.kind == :text
      raise "text with #{op}" unless ['INTERACT', 'NOT INTERACT'].include?(op) && n.empty?
      return poly((op == 'INTERACT' ? '%1 WITH TEXT ' : '%1 NOT WITH TEXT ') + "\"#{o.expr[1]}\" #{o.expr[0]}", self)
    end
    return poly("%1 #{op} (EXPAND EDGE %2 BY 0.001)#{c}", self, o) if o.edge?
    poly("%1 #{op} %2#{c}", self, o)
  end
  def interacting(o, *n); hier('INTERACT', o, *n); end
  def not_interacting(o); hier('NOT INTERACT', o); end
  def overlapping(o); hier('NOT OUTSIDE', o); end
  def not_overlapping(o); hier('OUTSIDE', o); end
  def not_outside(o); hier('NOT OUTSIDE', o); end
  def outside(o); hier('OUTSIDE', o); end
  def inside(o); hier('INSIDE', o); end
  def covering(o); hier('ENCLOSE', o); end
  def not_covering(o); hier('NOT ENCLOSE', o); end
  def non_squares; poly('NOT RECTANGLE %1 ASPECT == 1', self); end
  def with_area(*v); return poly("AREA %1 == #{fmt(v[0])}", self) if v.size == 1; a, b = v; b.nil? && a ? poly("AREA %1 >= #{fmt(a)}", self) : poly("AREA %1#{range(a, b)}", self); end
  # KLayout's bbox_min and bbox_max are the shorter and the longer side of the box around a polygon. Calibre's RECTANGLE takes its two constraints
  # in either order, so both sides are always constrained: "BY > 0" next to one value would accept a shape with only one of its sides right.
  def box(sides, neg = false); poly("%1 #{neg ? 'NOT ' : ''}INTERACT (RECTANGLE (EXTENTS %1) #{sides})", self); end
  def shorter(v); "== #{fmt(v)} BY >= #{fmt(v)}"; end
  def longer(v); "== #{fmt(v)} BY <= #{fmt(v)}"; end
  def with_bbox_max(*v)                                          # one side reaches a, both stay below b
    return box(longer(v[0])) if v.size == 1
    a, b = v; box(b ? "#{range(a, b).strip} BY < #{fmt(b)}" : "> 0 BY >= #{fmt(a)}")
  end
  def with_bbox_min(*v)                                          # both sides reach a, one stays below b
    return box(shorter(v[0])) if v.size == 1
    a, b = v; box("#{range(a, b).strip} BY #{a ? ">= #{fmt(a)}" : '> 0'}")
  end
  def without_bbox_min(v); box(shorter(v), true); end
  def without_bbox_max(v); box(longer(v), true); end
  def with_bbox_width(a, b); poly("%1 INTERACT ((EXTENTS %1) INTERACT (LENGTH (ANGLE (EXTENTS %1) == 0)#{range(a, b)}))".sub('INTERACT (LENGTH', 'WITH EDGE (LENGTH'), self); end
  def without_bbox_width(v); poly("%1 NOT INTERACT ((EXTENTS %1) WITH EDGE (LENGTH (ANGLE (EXTENTS %1) == 0) == #{fmt(v)}))", self); end
  def ongrid(g); err("OFFGRID %1 #{(g * 1000).round}", self); end                    # precision 1000: database units of 1 nm
  # ---- circles and octagons of pads, as IHP's deck finds them
  def circle; poly('VERTEX (%1 INTERACT (RECTANGLE (EXTENTS %1) ASPECT == 1)) >= 16', self); end
  def octagon; poly('(VERTEX (%1 INTERACT (RECTANGLE (EXTENTS %1) ASPECT == 1)) == 8) NOT WITH EDGE (ANGLE (NOT ANGLE (NOT ANGLE %1 == 0) == 90) > 45.5)', self); end
  # ---- edges
  def edges; edge? ? self : edge('ANGLE %1 >= 0 <= 90', self); end
  def with_angle(a, b = nil, *o)
    if edge?
      a, b = (b.is_a?(Numeric) ? [a, b] : [a, nil]); return edge(b ? "ANGLE %1 >= #{a} <= #{b}" : "ANGLE %1 == #{a}", self)
    end
    err("INT %1 < 0.005 ABUT > 0 < #{b} SINGULAR", self)          # corners sharper than b
  end
  def without_angle(a, *o); edge("NOT ANGLE %1 == #{a}", self); end
  def with_length(a, b = nil); edge("LENGTH %1#{range(a, b)}", self); end
  def inside_part(o); edge('%1 INSIDE EDGE %2', self, o); end
  def extended(*a)
    h = a[0].is_a?(Hash) ? a[0] : { begin: a[0], end: a[1], out: a[2], in: a[3] }
    s = ''; s += " INSIDE BY #{fmt(h[:in])}" if h[:in].to_f > 0; s += " OUTSIDE BY #{fmt(h[:out])}" if h[:out].to_f > 0
    poly("EXPAND EDGE %1#{s}", self)
  end
  # ---- distances
  def nets; NetLayer.new(self); end
  def dist(op, o, v, *opt)
    s = ''
    opt.each do |x|
      case x.kind
      when :euclidian then nil
      when :projection then s += ' OPPOSITE'
      when :limits then s += " PROJECTING#{range(x.a, x.b)}"
      when :eq then s += ' CONNECTED'
      when :ne then s += ' NOT CONNECTED'
      when :notouch then nil
      else raise "option #{x.kind}"
      end
    end
    touch = opt.any? { |x| x.kind == :notouch } ? ' ABUT > 0 < 90 SINGULAR' : ' ABUT < 90 SINGULAR'
    touch = '' if opt.any? { |x| x.kind == :limits && x.a }        # a least common run: edges that only meet have none
    touch = touch.sub(' SINGULAR', '') if edge? || o&.edge?      # corners that touch in a point exist for polygons only
    o ? err("#{op} %1 %2 < #{fmt(v)}#{touch}#{s}", self, o) : err("#{op} %1 < #{fmt(v)}#{touch}#{s}", self)
  end
  def width(v, *o); dist('INT', nil, v, *o); end
  def space(v, *o); dist('EXT', nil, v, *o); end
  def sep(l, v, *o); dist('EXT', l.is_a?(NetLayer) ? l.layer : l, v, *o); end
  def enclosed(l, v, *o); dist('ENC', l, v, *o); end
  def enclosing(l, v, *o); l.dist('ENC', self, v, *o); end
  def polygons                                                   # error edge pairs as polygons
    return self unless kind == :err
    expr == BOTH ? deps[0].polygons.join(deps[1].polygons) : poly(expr + ' REGION', *deps)
  end
  # ---- the rest
  def output(name, text = ''); $rules << [name, text.gsub(/\s+/, ' ').strip, self]; end
  def is_empty?; @tested = true; false; end                      # rules for "if there is any": see not()
  def forget; end
  def dup; self; end
  def texts(p); Layer.make(:text, [@expr[0], p.gsub('*', '?')]); end
  def method_missing(m, *a); raise "#{m}(#{a.map { |x| x.is_a?(Layer) ? x.kind : x }.join(', ')}) on a #{kind} layer is not known to the converter"; end
  def respond_to_missing?(*); false; end
end
class Middle                                                      # the middles of the shapes; always grown to squares
  def initialize(l); @l = l; end
  def sized(d); @l.poly("EXTENTS %1 CENTERS #{@l.fmt(2 * d)}", @l); end
end
class NetLayer                                                    # layer with its nets
  attr_reader :layer
  def initialize(l); @layer = l; end
  def space(v, *o); @layer.space(v, *o); end
  def sep(l, v, *o); @layer.edges.sep(l.layer.edges, v, *o); end  # edges, because EXT leaves out the sides of a polygon inside the other layer
  def forget; end
end
Dev = Struct.new(:kind, :name)
class Nothing; def method_missing(*); self; end; def respond_to_missing?(*); true; end; end
class Deck
  def initialize(names); @names = names; end
  def polygons(l, d = 0)
    n = @names[[l, d]] || "L#{l}_#{d}"; x = Layer.make(:poly, nil, *[]) if false
    @drawn ||= {}; @drawn[[l, d]] ||= Layer.make(:drawn, [n, l, d]).tap { |y| y.name = n; y.instance_variable_set(:@kind, :poly) }
  end
  attr_reader :drawn, :labels_
  def input(*a); polygons(*a); end
  def labels(l, d = 0); @labels_ ||= {}; @labels_[[l, d]] ||= Layer.make(:text, ["T#{l}_#{d}", '']); end
  def extent(*); Layer.make(:poly, 'EXTENT'); end
  # ---- LVS: classes of devices and what is asked of the netlists
  def cell_name; 'x'; end
  def dbu; 0.001; end
  def mos4(n, *); Dev.new(:mos4, n); end
  def bjt3(n, *); Dev.new(:bjt3, n); end
  def diode(n, *); Dev.new(:diode, n); end
  def resistor(n, *); Dev.new(:resistor, n); end
  def extract_devices(d, l); $devices << [d.is_a?(Dev) ? d.kind : d.class.name.split('::').last.to_sym, d.name, l]; end
  %w[schematic netlist target_netlist report_lvs align compare flag_missing_ports max_res min_caps connect_implicit].each { |m| define_method(m) { |*| Nothing.new } }
  def as_boxes; nil; end
  def source(*); self; end
  def report(*); end
  def threads(*); end
  def deep; end
  def flat; end
  def tiles(*); end
  def tile_borders(*); end
  def cheat(*); yield; end
  def connect(a, b); $connect << [a, b]; end
  def euclidian; Opt.new(:euclidian); end
  def projection; Opt.new(:projection); end
  def projection_limits(a, b); Opt.new(:limits, a, b); end
  def absolute; Opt.new(:absolute); end
  def octagon_limit; Opt.new(:octagon); end
  def without_touching_edges; Opt.new(:notouch); end
  def props_eq; Opt.new(:eq); end
  def props_ne; Opt.new(:ne); end
  def run(text, file); b = binding; eval(text, b, file); b; end
end
load File.join(File.dirname(File.expand_path(__FILE__)), 'decks.rb')
def read_deck(f)                                                 # with its included files; each keeps its own __FILE__
  File.read(f, encoding: 'UTF-8').gsub('__FILE__', "'#{f}'").lines.map { |l| l =~ /^\s*# %include\s+(\S+)/ ? read_deck(File.join(File.dirname(f), $1)) : l }.join
end
# Calibre's text matching ignores case, so IHP's helper that writes [Nn][Pp][Nn] is not needed; pads: see circle and octagon above
HELPERS = { 'glob_to_case_insensitive_glob' => 'def glob_to_case_insensitive_glob(g); g; end',
            'get_circle' => 'def get_circle(l); l.circle; end', 'get_octagon' => 'def get_octagon(l); l.octagon; end' }
def prepare(text)
  HELPERS.each { |n, d| text = text.sub(/^def #{n}\(.*?^end\n/m, d + "\n") }
  text.sub(/^logger = MultiLogger.*$/, "logger = Object.new\ndef logger.info(*); end\ndef logger.warn(*); end\ndef logger.error(m); raise m; end")
end
# ---- LVS: one DEVICE statement for each call of extract_devices in IHP's deck. Layers come from the deck; the measured properties are areas,
# perimeters and shared edges, because Calibre has no "width of the box". A device with a row of emitters is one device for each emitter.
AP = 'PROPERTY a, p  a = AREA(%s)  p = PERIMETER(%s)'
def statement(name, seed, pins, prop = nil, swap = nil, aux = nil)
  "DEVICE #{name} #{seed.name} " + pins.map { |p, l| "#{l.name}(#{p})" }.join(' ') + (aux ? " <#{aux}>" : '') + (swap ? " (#{swap})" : '') + (prop ? "\n  [ #{prop} ]" : '') + "\n"
end
def also(a, b); a == b ? '' : "CONNECT #{a.name} #{b.name}\n"; end      # a pin box and the layer it stands for
def device(kind, n, l)
  ap = ->(x) { format(AP, x.name, x.name) }
  case kind
  when :mos4
    g = l['G'].name; own = ''
    if n =~ /hv_pmos/   # the gate ends of a varactor are no transistors; KLayout drops them as unconnected
      own = "#{n}_gate = #{g} NOT INTERACT #{$named.(:varicap_core).name}\n"; g = "#{n}_gate"
    end
    # source or drain between two gates: each gets half. The gate is added because Calibre drops a device that meets nothing of an extra layer
    own += "#{n}_two = #{l['SD'].name} INTERACT #{g} == 2\n#{n}_shared = #{n}_two OR #{g}\n"
    half = ->(k, f, x) { "#{k} = #{f}(#{x})\n    IF (AREA_COMMON(#{x}, #{n}_shared) > 0) #{k} = #{k} / 2" }
    own + statement("M(#{n})", Struct.new(:name).new(g), [['G', l['tG']], ['S', l['SD']], ['D', l['SD']], ['B', l['W']]],
      "PROPERTY W, L, AS, AD, PS, PD\n    W = 0.5 * (PERIMETER_COINCIDE(#{g}, S) + PERIMETER_COINCIDE(#{g}, D))  L = AREA(#{g}) / W\n    " +
      [half.('AS', 'AREA', 'S'), half.('AD', 'AREA', 'D'), half.('PS', 'PERIMETER', 'S'), half.('PD', 'PERIMETER', 'D')].join("\n    "), nil, "#{n}_shared")
  when :GeneralNTerminalExtractor
    c = l['core'].name
    case n
    when /^r/ then statement(n, l['core'], [['PLUS', l['ports']], ['MINUS', l['ports']], ['SUB', l['sub_mk']]],
      "PROPERTY w, l  w = 0.5 * (PERIMETER_COINCIDE(#{c}, PLUS) + PERIMETER_COINCIDE(#{c}, MINUS))  l = AREA(#{c}) / w", 'PLUS MINUS')
    when /^ind/      # the ports are told apart by IHP's labels LA, LB, LC
      t = (n =~ /3/ ? { 'LA' => :ind_la_cross, 'LC' => :ind_lc_wind, 'LB' => :ind_lb_cross } : { 'LA' => :ind_port_la, 'LB' => :ind_port_lb }).map { |k, v| [k, $named.(v)] }
      t.map { |_, x| also(l['ports'], x) }.join + "#{n}_seed = #{c} INTERACT #{l['dev_mk'].name}\nDEVICE #{n} #{n}_seed #{t.map { |k, x| "#{x.name}(#{k})" }.join(' ')} #{l['sub_mk'].name}(B)\n"
    when /varicap/      # one device for each well; both gates and all fingers belong to it; the narrow ends of the gates (0.24 um at most) do not count
      gate = $named.(:varicap_poly_port); well = $named.(:varicap_diff_port)
      also(l['ports'], gate) + also(l['ports'], well) + "#{n}_seed = #{l['dev_mk'].name} AND #{$wells['p'].name}\nDEVICE #{n} #{n}_seed #{gate.name}(G1) #{well.name}(W) #{gate.name}(G2) #{$wells['n'].name}(SUB) <#{n}_core> (G1 G2)\n  [ #{format(AP, "#{n}_core", "#{n}_core")} ]\n#{n}_core = SIZE #{c} BY 0.121 UNDEROVER\n"
    else raise "#{n}: no DEVICE statement for this device yet"
    end
  when :CapMomExtractor
    # The two ports can lie on any two metals, also one over the other. Calibre swaps pins only within one layer, so all ports go to one layer;
    # where a port lies over another, the upper one is a small square there and the lower one leaves it out, so that they do not touch.
    m = %w[m1p m2p m3p m4p m5p].map { |k| l[k].name }.uniq; q = ->(i) { "#{n}_#{i}" }; out = +''
    m.each_with_index do |p, i|
      out << (i.zero? ? "#{q.(:low0)} = COPY #{p}\n" : "#{q.("under#{i}")} = #{i > 1 ? 'OR' : 'COPY'} #{m[0...i].join(' ')}\n#{q.("mid#{i}")} = EXTENTS (#{p} INTERACT #{q.("under#{i}")}) CENTERS 0.1\n#{q.("low#{i}")} = (#{p} NOT INTERACT #{q.("under#{i}")}) OR #{q.("mid#{i}")}\n")
    end
    mids = (1...m.size).map { |i| q.("mid#{i}") }
    m.each_with_index do |p, i|
      above = mids[i..-1] || []
      out << (above.empty? ? "#{q.("port#{i}")} = COPY #{q.("low#{i}")}\n" : "#{q.("port#{i}")} = #{q.("low#{i}")} NOT (SIZE #{above.size > 1 ? "(OR #{above.join(' ')})" : above[0]} BY 0.01)\n") << "CONNECT #{p} #{q.("port#{i}")}\nCONNECT #{q.("port#{i}")} #{n}_port\n"
    end
    out + "#{n}_port = OR #{m.each_index.map { |i| q.("port#{i}") }.join(' ')}\nDEVICE #{n} #{l['core'].name} #{n}_port(PLUS) #{n}_port(MINUS) (PLUS MINUS)\n"
  when :IsolboxExtractor then statement(n, l['MK'], [['S', l['S']], ['I', l['I']], ['BN', l['BN']]], ap.(l['MK']))
  when :MIMCAPExtractor
    statement(n, l['core'], [['PLUS', l['top_mim']], ['MINUS', l['btm_mim']]] + (l['sub_mk'] ? [['BN', l['sub_mk']]] : []), ap.(l['core']))
  when :MOSCAPExtractor
    statement(n, l['core'], [['G', l['gate_port']], ['B', $wells[n =~ /_p$/ ? 'p' : 'n']]], ap.(l['core']))
  when :CustomBJTExtractor
    (l['S'] ? '' : also(l['B'], l['tB'])) + also(l['C'], l['tC']) +
      statement(n, l['E'], [['C', l['C']], ['B', l['S'] ? l['tB'] : l['B']], ['E', l['tE']]] + (l['S'] ? [['S', l['tS']]] : []), ap.(l['E']))
  when :diode
    case n
    when /tap/ then statement(n, l['P'], [['TIE', l['P']], ['WELL', l['N']]], ap.(l['P']))
    when /antenna/ then x = n == 'dantenna' ? l['N'] : l['P']; statement(n, x, [['A', l['P']], ['C', l['N']]], ap.(x))
    else statement(n, l['P'], [['A', l['P']], ['C', l['N']]])
    end
  when :resistor
    r = l['R'].name
    statement(n, l['R'], [['PLUS', l['C']], ['MINUS', l['C']]], "PROPERTY w, l  w = 0.5 * (PERIMETER_COINCIDE(#{r}, PLUS) + PERIMETER_COINCIDE(#{r}, MINUS))  l = AREA(#{r}) / w", 'PLUS MINUS')
  when :bjt3
    also(l['B'], l['tB']) + also(l['C'], l['tC']) + statement(n, l['E'], [['C', l['C']], ['B', l['B']], ['E', l['tE']]])
  else raise "#{n}: no DEVICE statement for #{kind} yet"
  end
end
if $deck && !$as_library
  $rules = []; $connect = []; $devices = []; $input = $lvs ? 'x' : nil; $topcell = 'x'; $schematic = $target_netlist = '/dev/null'; $report = '/dev/null'; $log = '/dev/null'
  ($switches || '').split(',').each { |s| k, v = s.split('='); eval("$#{k} = v") }
  text = replace_helpers(read_deck($deck), $deck, $sum); names = {}
  text.scan(/^(\w+)\s*=\s*(?:get_polygons\(|source\.polygons\(")(\d+)[,\/]\s*(\d+)"?\)/) { |n, l, d| names[[l.to_i, d.to_i]] ||= n }
  deck = Deck.new(names); b = deck.run(prepare(text), $deck)
  # names: the variables of IHP's deck where they hold a layer
  used = names.values.to_h { |n| [n.downcase, true] }              # Calibre does not tell Via1 from via1
  vars = b.local_variables.map { |v| [v, b.local_variable_get(v)] } + Deck.constants(false).map { |v| [v, Deck.const_get(v)] }
  vars.each { |v, x| v = v.to_s; next unless x.is_a?(Layer) && x.name.nil? && !used[v.downcase]; x.name = v; used[v.downcase] = true }
  Layer.all.each { |x| x.name ||= "x#{x.id}" }
  fill = nil; fill = ->(x) { x.expr.gsub(/%(\d)/) { y = x.deps[$1.to_i - 1]; y.kind == :err ? fill.(y) : y.name } }
  need = {}; visit = ->(x) { next if need[x]; x.deps.each(&visit); need[x] = true }
  $rules.each { |_, _, x| visit.(x) }; $connect.flatten.each(&visit)
  $devices.each { |_, _, l| l.each_value(&visit) }
  svrf = +''; texts = []; via = ($vias || '').split(',').to_h { |x| x.split(':') }
  deck.drawn.values.select { |x| need[x] }.each_with_index { |x, i| svrf << "LAYER MAP #{x.expr[1]} DATATYPE #{x.expr[2]} #{1001 + i}\nLAYER #{x.name} #{1001 + i}\n" }
  (deck.labels_ || {}).each_with_index { |((l, d), x), i| svrf << "LAYER MAP #{l} TEXTTYPE #{d} #{3001 + i}\nLAYER #{x.expr[0]} #{3001 + i}\n" }
  svrf << "\n"
  # an operation on nets sees the connections that stand before it; what is made from its result comes after it
  state = ->(x) { [x.net, *x.deps.map(&state)].compact.max }
  derived = need.keys.select { |x| x.kind != :text && x.kind != :err && x.expr.is_a?(String) }.group_by(&state)
  lines = ->(l) { (l || []).each { |x| svrf << "#{x.name} = #{fill.(x)}\n" } }
  svrf << "DRC INCREMENTAL CONNECT YES\n" if derived.size > 1
  lines.(derived.delete(nil)); svrf << "\n"
  $connect.uniq.each_with_index { |(a, c), i|
    lines.(derived.delete(i)); next if a.equal?(c)
    t, m = [a, c].partition { |x| x.kind == :text }
    v, o = [a, c].partition { |x| via[x.name] }      # a contact joins the metal above with whatever lies below; extraction needs to know it as a contact
    if t.empty? && v.size == 1 then svrf << "CONNECT #{via[v[0].name]} #{o[0].name} BY #{v[0].name}\n" unless o[0].name == via[v[0].name]
    elsif t.empty? then svrf << "CONNECT #{a.name} #{c.name}\n"
    elsif t[0].expr[1] == '' then svrf << "ATTACH #{t[0].expr[0]} #{m[0].name}\n"; texts |= [t[0].expr[0]]      # names chosen by a pattern are not taken over
    end }
  lines.(derived.delete($connect.uniq.size)); raise 'layers left over' if derived.any?
  texts.each { |t| svrf << "TEXT LAYER #{t}\nPORT LAYER TEXT #{t}\n" }
  $named = ->(v) { b.local_variable_get(v) }; $wells = $devices.select { |k, n, _| k == :mos4 }.to_h { |_, n, l| [n =~ /pmos/ ? 'p' : 'n', l['W']] }      # the bulk under n and p transistors
  $devices.each { |k, n, l| svrf << device(k, n, l) }
  svrf << "\n"
  show = ->(x) { x.kind == :err ? fill.(x).split("\n").map { |l| l.strip =~ /^\w+$/ ? "COPY #{l.strip}" : l.strip } : ["COPY #{x.name}"] }
  $rules.group_by(&:first).each do |n, r|
    svrf << "#{n} {\n" + r.map { |_, t, _| t }.uniq.first(1).map { |t| "  @ #{t}\n" }.join + r.flat_map { |_, _, x| show.(x) }.uniq.map { |l| "  #{l}\n" }.join + "}\n"
  end
  File.write($out, "// GENERATED by calibre/convert.rb from IHP's #{File.basename($deck)} (Apache License 2.0). Do not edit.\n" + svrf)
  puts "#{$rules.map(&:first).uniq.size} rules, #{need.size} layers, #{$connect.uniq.size} connections" + ($lvs ? ", #{$devices.size} devices" : '')
end
