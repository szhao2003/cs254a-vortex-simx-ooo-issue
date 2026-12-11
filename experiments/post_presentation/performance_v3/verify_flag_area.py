"""Independent mapped-cell area sum and input/output constraint audit."""
import csv,json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent;OUT=HERE/'results/fcsr_rtl'
lib=Path('/home/zhao2003/cs254a_project3/rtl_tools/NangateOpenCellLibrary_typical.lib').read_text();areas={}
for m in re.finditer(r'cell\s*\(\s*([^\)]+)\s*\)\s*\{(.*?)(?=\n  cell|\Z)',lib,re.S):
 a=re.search(r'\barea\s*:\s*([\d.]+)',m[2])
 if a:areas[m[1].strip().strip('"')]=float(a[1])
checks=[]
for r in csv.DictReader((OUT/'costs.csv').open()):
 d=OUT/f"w{r['warps']}-shared{r['shared']}";counts=json.loads((d/'cell-counts.json').read_text());assert not set(counts)-set(areas)
 total=sum(areas[k]*n for k,n in counts.items());assert abs(total-float(r['area_um2']))<.01
 assert not re.search(r'^(Error|Warning):',(d/'sta.log').read_text(),re.M)
 checks.append(dict(warps=int(r['warps']),shared=int(r['shared']),cell_area_sum_um2=total,reported_um2=float(r['area_um2']),passed=True))
(OUT/'area_checks.json').write_text(json.dumps(checks,indent=2));print(json.dumps(checks,indent=2))
