; One schematic with an instance of every test case whose cell has a symbol; every terminal gets a pin <case>_<terminal>.
load(strcat(getShellEnvVar("SG_GEN") "/settings.il")) load(strcat(getShellEnvVar("SG_GEN") "/cases.il"))
let((cv m inst x y log k b px py dx dy w)
  log = outfile("./sch.txt")
  dbCreateLib("sgsch" strcat(getWorkingDir() "/sgsch"))
  cv = dbOpenCellViewByType("sgsch" "lvsall" "schematic" "schematic" "w")
  k = 0
  foreach(c sgCases
    when(m = dbOpenCellViewByType(sgConf->library cadr(c) "symbol" nil "r")
      x = 3.0*mod(k 20)  y = -3.0*(k/20)  k = k+1
      inst = dbCreateInst(cv m car(c) x:y "R0")
      foreach(p caddr(c) dbReplaceProp(inst car(p) cadr(p) caddr(p)))
      foreach(tm m~>terminals
        b = car(tm~>pins)~>fig~>bBox
        px = (caar(b)+caadr(b))/2  py = (cadar(b)+cadadr(b))/2
        dx = if(abs(px) >= abs(py) && px != 0 if(px>0 0.0625 -0.0625) 0)
        dy = if(dx != 0 0 if(py>=0 0.0625 -0.0625))
        w = car(schCreateWire(cv "draw" "full" list(x+px:y+py x+px+dx:y+py+dy) 0.0625 0.0625 0))
        schCreateWireLabel(cv w x+px+dx:y+py+dy strcat(car(c) "_T_" tm~>name) "lowerLeft" "R0" "stick" 0.0625 nil))))
  fprintf(log "instances %d check %L\n" k schCheck(cv))
  dbSave(cv) dbClose(cv)
  close(log))
exit()
