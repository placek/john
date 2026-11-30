-- Filtr pandoc dla ePUB: wycina sekcję „Nota warsztatowa" (poziom 2) razem
-- z podsekcjami — tak samo jak przeglądarka i PDF (zob. CLAUDE.md).
local pomijaj = false

function Pandoc(doc)
  local wynik = {}
  for _, blok in ipairs(doc.blocks) do
    if blok.t == "Header" and blok.level <= 2 then
      pomijaj = (blok.level == 2
                 and pandoc.utils.stringify(blok.content) == "Nota warsztatowa")
    end
    if not pomijaj then wynik[#wynik + 1] = blok end
  end
  doc.blocks = wynik
  return doc
end
