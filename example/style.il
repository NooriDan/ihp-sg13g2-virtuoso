; The style of the drawings: one font, three text sizes, the colour (layer) by what a text is. The values are in [style] of config/ota.toml.
stStyle = otConf->style
procedure(stLayer(role) let((r) r = get(stStyle->role role) list(car(r) cadr(r))))
procedure(stSize(role) get(stStyle concat(caddr(get(stStyle->role role)))))
procedure(stText(cv xy text role @optional (just "lowerLeft")) dbCreateLabel(cv stLayer(role) xy text just "R0" stStyle->font stSize(role)))
; a thin box round a group, its heading above the upper left corner
procedure(stBox(cv box heading)
  dbCreateRect(cv stLayer('box) box) stText(cv xCoord(car(box)):yCoord(cadr(box))+0.05 heading 'heading))
; the frame of a sheet with the title block in its lower right corner
procedure(stSheet(cv box function)
  let((x (c otConf->cell) (w stStyle->title_width) (x2 xCoord(cadr(box))) (y yCoord(car(box))) (split stStyle->title_split))
    x = x2-w
    schCreateNoteShape(cv "rectangle" "solid" box) schCreateNoteShape(cv "rectangle" "solid" list(x:y x2:y+0.75))
    foreach(h '(0.25 0.5) schCreateNoteShape(cv "line" "solid" list(x:y+h x2:y+h)))
    schCreateNoteShape(cv "line" "solid" list(x+split:y x+split:y+0.25))
    foreach(e append(unless(c->author == "" list(list(split 0.5 "designer" c->author 'title 0.5)))
        list(list(0.0 0.5 "cell" cv~>cellName 'heading 0.5) list(0.0 0.25 "function" function 'title 0.5) list(0.0 0.0 "project" c->project 'title 0.5)
          list(split 0.0 "rev" strcat(c->revision "  " getShellEnvVar("SG_DATE")) 'title 0.3)))
      stText(cv x+car(e)+0.05:y+cadr(e)+0.0875 caddr(e) 'caption) stText(cv x+car(e)+nth(5 e):y+cadr(e)+0.08 nth(3 e) nth(4 e)))))
