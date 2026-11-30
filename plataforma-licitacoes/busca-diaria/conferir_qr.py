"""Confere se os QR codes do PDF são lidos e apontam para o edital no PNCP.
Renderiza cada página a 200 dpi, recorta a coluna dos QR (lado esquerdo dos cartões) em janelas e lê com OpenCV.
Uso: python3 conferir_qr.py relatorio.pdf [quantidade_esperada]"""
import glob, subprocess, sys, tempfile
import cv2

pdf = sys.argv[1]; esperado = int(sys.argv[2]) if len(sys.argv) > 2 else None
tmp = tempfile.mkdtemp()
subprocess.run(["pdftoppm", "-r", "200", "-png", pdf, f"{tmp}/p"], check=True)
det = cv2.QRCodeDetector(); links = []
for f in sorted(glob.glob(f"{tmp}/p-*.png")):
    im = cv2.imread(f); h, w = im.shape[:2]
    for y0 in range(0, h - 150, 60):
        for lx in (0.25, 0.3):
            t = det.detectAndDecode(im[y0:y0 + 420, 0:int(w * lx)])[0]
            if t and t not in links:
                links.append(t)
ok = all(t.startswith("https://pncp.gov.br/app/editais/") for t in links)
print(f"{len(links)} QR lidos e diferentes" + (f" de {esperado} esperados" if esperado else "") + f"; todos abrem edital no PNCP: {ok}")
sys.exit(0 if links and ok and (esperado is None or len(links) == esperado) else 1)
