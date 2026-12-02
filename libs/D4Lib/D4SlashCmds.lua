local ADDON_NAME, D4 = ...
-- hazle fork: slash commands go through SlashCmdList, the game's own way. Upstream hooked
-- OnKeyDown/OnTextChanged/OnEnterPressed on every chat edit box to catch its commands; that ran
-- addon code inside every Enter press in chat, so a protected action typed there (an emote like
-- /wave in a battleground) was blocked: "Interface action failed because of an AddOn".
local cmds = {}
local count = 0

local function Register(key, func)
    count = count + 1
    local id = "D4_" .. string.upper(string.gsub(ADDON_NAME or "ADDON", "[^%w]", "")) .. "_" .. count
    _G["SLASH_" .. id .. "1"] = key
    SlashCmdList[id] = func
end

function D4:AddSlash(name, func)
    if type(name) ~= "string" then return end
    if type(func) ~= "function" then return end
    local key = "/" .. string.lower(name)
    if cmds[key] then return end
    cmds[key] = func
    Register(key, function(args) func(args or "") end)
end

function D4:AddSlashAlias(name, target)
    if type(name) ~= "string" then return end
    if type(target) ~= "string" then return end
    target = string.match(target, "^/?([^%s]+)$")
    if not target then return end
    local key = "/" .. string.lower(name)
    if cmds[key] then return end
    local targetKey = "/" .. string.lower(target)
    cmds[key] = targetKey
    Register(key, function(args)
        local func = cmds[targetKey]
        if type(func) == "function" then func(args or "") end
    end)
end
