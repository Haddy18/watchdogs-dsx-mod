-- watchdogs-dsx state probe for NexusTools (Watch Dogs 1).
-- Runs on every update tick inside the game world and writes
-- %LOCALAPPDATA%\watchdogs-state.txt, the file read by watchdogs_dsx.asi.
--
-- NexusTools returns entity ids as strings ("10074736894400043386") and the
-- native getters take them as strings too; passing a Lua number loses the low
-- bits and the call returns nil.  watchdogs-state-debug.txt records the raw
-- answer of every call.

local LOCAL = os.getenv("LOCALAPPDATA") or "C:\\Users\\Public"
local STATE_FILE = LOCAL .. "\\watchdogs-state.txt"
local DEBUG_FILE = LOCAL .. "\\watchdogs-state-debug.txt"

local s = Script("watchdogs_dsx_state")
local n = 0
local last_id_raw = nil

local INVALID_ID = "18446744073709551615"
local INVALID = 1.8446744073709552e19

local function raw_call(name, ...)
    local f = rawget(_G, name)
    if type(f) ~= "function" then return nil, "missing" end
    local ok, a, b = pcall(f, ...)
    if not ok then return nil, "err: " .. tostring(a) end
    return a, b
end

local function as_num(v)
    if type(v) == "number" then return v end
    if type(v) == "boolean" then return v and 1 or 0 end
    if type(v) == "string" then return tonumber(v) end
    return nil
end

local function valid_entity(v)
    if v == nil then return false end
    if tostring(v) == INVALID_ID then return false end
    local num = tonumber(v)
    return num ~= nil and num > 0 and num < INVALID
end

local function raw_str(...)
    local v, why = raw_call(...)
    if why then return tostring(why) end
    return type(v) .. " " .. tostring(v)
end

local function write_debug(id_raw, vals)
    local f = io.open(DEBUG_FILE, "w")
    if not f then return end
    local lines = {
        "GetLocalPlayerEntityId: " .. tostring(id_raw) .. " (" .. type(id_raw) .. ")",
        "GetCurrentVehicleEntityId: " .. raw_str("GetCurrentVehicleEntityId", id_raw),
        "GetVehicleSpeed: " .. raw_str("GetVehicleSpeed", id_raw),
        "IsMoveableEntityPaused: " .. raw_str("IsMoveableEntityPaused", id_raw),
        "IsEntityInVehicle: " .. raw_str("IsEntityInVehicle", id_raw),
        "IsLoadingScreenDisplayed: " .. raw_str("IsLoadingScreenDisplayed"),
        "GetGameTime: " .. raw_str("GetGameTime"),
        "GetCurrentGameModeName: " .. raw_str("GetCurrentGameModeName"),
        "IsNarrativePlayingInTheQueue: " .. raw_str("IsNarrativePlayingInTheQueue"),
        string.format("state: car=%s speed=%s clock=%s mode=%s cine=%s paused=%s",
            tostring(vals.car), tostring(vals.speed), tostring(vals.clock),
            tostring(vals.mode), tostring(vals.cine), tostring(vals.paused)),
    }
    f:write(table.concat(lines, "\n"))
    f:close()
end

local function write_state()
    local loading = as_num((raw_call("IsLoadingScreenDisplayed")))
    local id_raw = raw_call("GetLocalPlayerEntityId")
    if valid_entity(id_raw) then last_id_raw = id_raw end
    local uid = valid_entity(id_raw) and id_raw or last_id_raw

    local car, speed, clock, paused, cine = 0, 0, 0, 0, -1
    local mode = "-"
    if loading == 0 and uid then
        local veh = raw_call("GetCurrentVehicleEntityId", uid)
        if valid_entity(veh) then car = 1 end
        if car == 0 then
            local inv = as_num((raw_call("IsEntityInVehicle", uid)))
            if inv == 1 then car = 1 end
        end
        speed = as_num((raw_call("GetVehicleSpeed", uid))) or 0
        if speed == 0 and valid_entity(veh) then
            speed = as_num((raw_call("GetVehicleSpeed", veh))) or 0
        end
        paused = as_num((raw_call("IsMoveableEntityPaused", uid))) or 0
        clock = as_num((raw_call("GetGameTime"))) or 0
        local m = raw_call("GetCurrentGameModeName")
        if type(m) == "string" and m ~= "" then mode = m end
        cine = as_num((raw_call("IsNarrativePlayingInTheQueue"))) or -1
    end

    local vals = {car = car, speed = speed, clock = clock, mode = mode, cine = cine, paused = paused}
    local uid_num = tonumber(uid) or -1
    local f = io.open(STATE_FILE, "w")
    if f then
        f:write(string.format("loading=%d id=%.0f car=%d speed=%.4f clock=%.4f mode=%s cine=%d paused=%d",
            loading or 0, uid_num, car, speed, clock, mode, cine, paused))
        f:close()
    end
    if n % 120 == 0 then
        write_debug(uid, vals)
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
