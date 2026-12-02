-- Pandoc filter for the ePUB: drops the "Nota warsztatowa" section (level 2)
-- together with its subsections — same as the browser and the PDF (see CLAUDE.md).
local skipping = false

function Pandoc(doc)
  local result = {}
  for _, block in ipairs(doc.blocks) do
    if block.t == "Header" and block.level <= 2 then
      skipping = (block.level == 2
                 and pandoc.utils.stringify(block.content) == "Nota warsztatowa")
    end
    if not skipping then result[#result + 1] = block end
  end
  doc.blocks = result
  return doc
end
