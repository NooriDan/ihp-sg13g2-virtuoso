# klayout -rm calibre/nets.rb -r <deck>: evaluate_nets for KLayout before 0.30.5, which IHP's antenna deck asks for. A newer KLayout uses its own.
# Meaning as in KLayout's manual: an expression is evaluated for each net; "put" notes a value on the shapes of the first layer. The expressions of the
# deck are Ruby as well as KLayout expressions. For flat runs (one cell with all nets).
unless DRC::DRCEngine.method_defined?(:evaluate_nets)
  class ShapeValues
    attr_reader :shapes                                           # {polygon: {name: value}}
    def initialize(engine, shapes); @engine = engine; @shapes = shapes; end
    def +(o); ShapeValues.new(@engine, @shapes.merge(o.shapes) { |_, a, b| a.merge(b) }); end
    def merged_props; self; end
    def forget; end
    def value(n); @now[n]; end
    def put(n, v); @now[n] = v; end
    def evaluate(text, _vars, _keep); f = eval("proc { #{text} }"); @shapes.each_value { |v| @now = v; f.call }; self; end
    def selected_if(text)
      f = eval("proc { #{text} }")
      DRC::DRCLayer.new(@engine, RBA::Region.new(@shapes.select { |_, v| @now = v; f.call }.keys))
    end
  end
  class NetScope
    def initialize(area, others, put); @area = area; @others = others; @put = put; others.each_key { |k| define_singleton_method(k) { k } }; end
    def area(k = nil); k ? @others[k.to_s] : @area; end
    def put(n, v); @put[n] = v; end
    def run(text_); instance_eval(text_); end                     # here, so that no variable hides the name of a layer
  end
  class DRC::DRCEngine
    def evaluate_nets(first, others, text)
      l2n = l2n_data; raise 'evaluate_nets: flat runs only' if l2n.netlist.top_circuits.size > 1 || l2n.netlist.each_circuit.count > 1
      um2 = dbu * dbu; out = {}
      l2n.netlist.each_circuit { |c| c.each_net { |n|
        s = l2n.shapes_of_net(n, first.data, true).merged; next if s.is_empty?
        v = {}; NetScope.new(s.area * um2, others.to_h { |k, l| [k.to_s, l2n.shapes_of_net(n, l.data, true).merged.area * um2] }, v).run(text)
        s.each { |p| out[p.dup] = v.dup } } }
      ShapeValues.new(self, out)
    end
  end
end
