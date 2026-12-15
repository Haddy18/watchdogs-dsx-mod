-- watchdogs-dsx state probe for NexusTools (Watch Dogs 1).
-- Runs on every update tick inside the game world and writes
-- %LOCALAPPDATA%\watchdogs-state.txt, the file read by watchdogs_dsx.asi.
-- A second file, watchdogs-state-debug.txt, records the type and the error of
-- every call, to diagnose the NexusTools ScriptHook environment.

local LOCAL = os.getenv("LOCALAPPDATA") or "C:\\Users\\Public"
local STATE_FILE = LOCAL .. "\\watchdogs-state.txt"
local DEBUG_FILE = LOCAL .. "\\watchdogs-state-debug.txt"

local s = Script("watchdogs_dsx_state")
local n = 0
local last_id = nil

-- Returns a number, or nil and a reason.  Booleans become 0/1, numeric strings
-- are converted.
local function as_num(ok, v)
    if not ok then return nil, "err: " .. tostring(v) end
    local t = type(v)
    if t == "number" then return v end
    if t == "boolean" then return v and 1 or 0 end
    if t == "string" then
        local x = tonumber(v)
        if x then return x end
    end
    return nil, "type " .. t .. " (" .. tostring(v) .. ")"
end

local function call(name, ...)
    local f = rawget(_G, name)
    if type(f) ~= "function" then return nil, "missing (" .. type(f) .. ")" end
    local ok, v = pcall(f, ...)
    return as_num(ok, v)
end

local function raw_call(name, ...)
    local f = rawget(_G, name)
    if type(f) ~= "function" then return "missing" end
    local ok, v = pcall(f, ...)
    if not ok then return "err: " .. tostring(v) end
    return type(v) .. " " .. tostring(v)
end

-- Watch Dogs invalid entity id is 18446744073709551615 (~1.84e19); a real
-- player or vehicle id is around 1e19, so "under 1.8e19" means valid.
local function valid_id(v)
    return type(v) == "number" and v > 0 and v < 1.8e19
end

local function write_debug(id, loading, veh, speed, paused, clock, mode, cine)
    local f = io.open(DEBUG_FILE, "w")
    if not f then return end
    local lines = {
        "function GetLocalPlayerEntityId: " .. raw_call("GetLocalPlayerEntityId"),
        "function GetCurrentVehicleEntityId: " .. (type(rawget(_G, "GetCurrentVehicleEntityId")) == "function" and raw_call("GetCurrentVehicleEntityId", id or 0) or "missing"),
        "function GetVehicleSpeed: " .. (type(rawget(_G, "GetVehicleSpeed")) == "function" and raw_call("GetVehicleSpeed", id or 0) or "missing"),
        "function IsLoadingScreenDisplayed: " .. raw_call("IsLoadingScreenDisplayed"),
        "function IsMoveableEntityPaused: " .. (type(rawget(_G, "IsMoveableEntityPaused")) == "function" and raw_call("IsMoveableEntityPaused", id or 0) or "missing"),
        "function GetGameTime: " .. raw_call("GetGameTime"),
        "function GetCurrentGameModeName: " .. raw_call("GetCurrentGameModeName"),
        "function IsNarrativePlayingInTheQueue: " .. raw_call("IsNarrativePlayingInTheQueue"),
        "function IsEntityInVehicle: " .. (type(rawget(_G, "IsEntityInVehicle")) == "function" and raw_call("IsEntityInVehicle", id or 0) or "missing"),
        "function Game.GetLocalPlayerId: " .. ((type(Game) == "table" and type(Game.GetLocalPlayerId) == "function") and raw_call("Game.GetLocalPlayerId") or "missing"),
        string.format("parsed: id=%s loading=%s veh=%s speed=%s paused=%s clock=%s mode=%s cine=%s",
            tostring(id), tostring(loading), tostring(veh), tostring(speed),
            tostring(paused), tostring(clock), tostring(mode), tostring(cine)),
    }
    f:write(table.concat(lines, "\n"))
    f:close()
end

local function write_state()
    local loading, loading_why = call("IsLoadingScreenDisplayed")
    local id, id_why = call("GetLocalPlayerEntityId")
    if not valid_id(id) then
        local ok, g = pcall(function() return Game and Game.GetLocalPlayerId and Game.GetLocalPlayerId() end)
        local alt = ok and as_num(true, g) or nil
        if valid_id(alt) then id, id_why = alt, nil end
    end
    if valid_id(id) then last_id = id end
    local uid = valid_id(id) and id or last_id

    local car, speed, clock, paused, cine = 0, 0, 0, 0, -1
    local mode = "-"
    local veh, veh_why
    if loading == 0 and uid then
        veh, veh_why = call("GetCurrentVehicleEntityId", uid)
        if valid_id(veh) then car = 1 end
        if car == 0 then
            local inv, inv_why = call("IsEntityInVehicle", uid)
            if inv == 1 then car = 1 end
            if veh_why then veh_why = veh_why .. " / " .. tostring(inv_why) end
        end
        speed = call("GetVehicleSpeed", uid) or 0
        if speed == 0 and valid_id(veh) then
            speed = call("GetVehicleSpeed", veh) or 0
        end
        paused = call("IsMoveableEntityPaused", uid) or 0
        clock = call("GetGameTime") or 0
        local ok, m = pcall(function() return rawget(_G, "GetCurrentGameModeName") end)
        if ok and type(m) == "function" then
            local ok2, v = pcall(m)
            if ok2 and type(v) == "string" and v ~= "" then mode = v end
        end
        cine = call("IsNarrativePlayingInTheQueue") or -1
    end

    local f = io.open(STATE_FILE, "w")
    if f then
        f:write(string.format("loading=%d id=%.0f car=%d speed=%.4f clock=%.4f mode=%s cine=%d paused=%d",
            loading or 0, uid or -1, car, speed, clock, mode, cine, paused))
        f:close()
    end
    if n == 0 or n % 120 == 0 then
        write_debug(uid, loading, veh, speed, paused, clock, mode, cine)
        if n == 0 then
            local f2 = io.open(DEBUG_FILE, "a")
            if f2 then
                f2:write(string.format("\nwhy: id=%s loading=%s veh=%s", tostring(id_why), tostring(loading_why), tostring(veh_why)))
                f2:close()
            end
        end
    end
end

function s:OnLoad()
    write_state()
end

function s:OnUpdate()
    n = n + 1
    if n % 10 ~= 0 then return end
    write_state()
end
