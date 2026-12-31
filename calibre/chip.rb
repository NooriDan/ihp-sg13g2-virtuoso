# klayout -b -r calibre/chip.rb -rd gds=.. -rd cells=.. -rd out=..: one chip "all" with the cells of a list ("new-name cell" on each line), far apart
y = RBA::Layout.new; y.read($gds); top = y.create_cell('all'); x = h = z = 0; gap = (30 / y.dbu).to_i
File.readlines($cells).map(&:split).each do |name, cell|
  c = y.cell(cell) or next warn("no cell #{cell}")
  c = c.dup.tap { |d| d.name = name } if name != cell
  b = c.bbox; if x > 2000 / y.dbu then x = 0; z += h + gap; h = 0; end
  top.insert(RBA::CellInstArray.new(c.cell_index, RBA::Trans.new(x - b.left, z - b.bottom))); x += b.width + gap; h = [h, b.height].max
end
keep = top.called_cells + [top.cell_index]; y.each_cell.map(&:cell_index).reject { |i| keep.include?(i) }.each { |i| y.delete_cell(i) if y.is_valid_cell_index?(i) }
y.write($out)
