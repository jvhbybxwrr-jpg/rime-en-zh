-- rime.lua for the en_sent schema （英打中文·整句）
-- Binds the components in lua/en_sent.lua to the names used by
-- en_sent.schema.yaml.
local en_sent = require("en_sent")

en_sent_translator = en_sent.translator
en_sent_processor = en_sent.processor
en_rev_translator = en_sent.rev_translator
