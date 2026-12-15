-- watchdogs-dsx state probe for NexusTools (Watch Dogs 1).
-- Runs inside the game world and writes %LOCALAPPDATA%\watchdogs-state.txt,
-- the file read by watchdogs_dsx.asi.
--
-- Calls (all with the entity id as a string, never as a number):
--   local a = GetLocalPlayerEntityId()
--   local b = GetCurrentVehicleEntityId(a)
--   local c = b and IsEntityInVehicle(a, b)
--   local v = GetVehicleSpeed(a)       -- in a car only
-- Calling them with an id converted to a number made them return nil; calling
-- other functions with a string id crashed TroploNexusTools.ipe, so this
-- script calls nothing else.  watchdogs-state-debug.txt records the answers.

local LOCAL = os.getenv("LOCALAPPDATA") or "C:\\Users\\Public"
local STATE_FILE = LOCAL .. "\\watchdogs-state.txt"
local DEBUG_FILE = LOCAL .. "\\watchdogs-state-debug.txt"

local s = Script("watchdogs_dsx_state")
local n = 0
local last_id_raw = nil

do
    local f = io.open(DEBUG_FILE, "w")
    if f then f:write("script loaded\n"); f:close() end
end

local INVALID_ID = "18446744073709551615"
local INVALID = 1.8446744073709552e19

local function raw_call(name, ...)
    local f = rawget(_G, name)
    if type(f) ~= "function" then return nil, "missing" end
    local res = { pcall(f, ...) }
    if not res[1] then return nil, "err: " .. tostring(res[2]) end
    return res[2], res[3]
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

local function trace(line)
    local f = io.open(DEBUG_FILE, "a")
    if f then f:write(line .. "\n"); f:close() end
end

local function write_debug(id_raw, vals, extra)
    local f = io.open(DEBUG_FILE, "w")
    if not f then return end
    local lines = {
        "GetLocalPlayerEntityId: " .. tostring(id_raw) .. " (" .. type(id_raw) .. ")",
        "GetCurrentVehicleEntityId: " .. tostring(extra.veh),
        "IsEntityInVehicle: " .. tostring(extra.inv),
        "IsLoadingScreenDisplayed: " .. tostring(extra.loading),
        "GetGameTime: " .. tostring(extra.clock),
        "GetCurrentGameModeName: " .. tostring(extra.mode),
        string.format("state: loading=%s id=%s car=%s speed=%s clock=%s mode=%s paused=%s",
            tostring(vals.loading), tostring(id_raw), tostring(vals.car), tostring(vals.speed),
            tostring(vals.clock), tostring(vals.mode), tostring(vals.paused)),
    }
    f:write(table.concat(lines, "\n"))
    f:close()
end

local function write_state()
    local debug_now = (n == 0) or (n % 120 == 0)
    if n == 0 then
        local h = io.open(DEBUG_FILE, "w")
        if h then h:write("trace start\n"); h:close() end
    end

    local loading = as_num((raw_call("IsLoadingScreenDisplayed"))) or 0
    local id_raw = raw_call("GetLocalPlayerEntityId")
    if valid_entity(id_raw) then last_id_raw = id_raw end
    local uid = valid_entity(id_raw) and id_raw or last_id_raw

    local car = 0
    local speed = -1
    local clock = 0
    local mode = "-"
    local veh, inv = nil, nil
    if loading == 0 and uid then
        if debug_now then trace("before GetCurrentVehicleEntityId uid=" .. tostring(uid)) end
        veh = raw_call("GetCurrentVehicleEntityId", uid)
        if debug_now then trace("veh=" .. type(veh) .. " " .. tostring(veh)) end
        if valid_entity(veh) then
            car = 1
            if debug_now then trace("before IsEntityInVehicle") end
            inv = raw_call("IsEntityInVehicle", uid, veh)
            if debug_now then trace("inv=" .. type(inv) .. " " .. tostring(inv)) end
            if as_num(inv) == 0 then car = 0 end
        else
            if debug_now then trace("no vehicle id: not in a vehicle") end
        end
        if car == 1 then
            -- Real vehicle speed.  If the call ever fails, speed stays -1
            -- and the mod keeps the brake wall on while in a car.
            local sp = raw_call("GetVehicleSpeed", uid)
            if as_num(sp) then speed = as_num(sp) end
        end
        if debug_now then trace("before clock/mode") end
        clock = as_num((raw_call("GetGameTime"))) or 0
        local m = raw_call("GetCurrentGameModeName")
        if type(m) == "string" and m ~= "" then mode = m end
    end

    local vals = {loading = loading, car = car, speed = speed, clock = clock, mode = mode, paused = 0}
    local uid_num = tonumber(uid) or -1
    local f = io.open(STATE_FILE, "w")
    if f then
        f:write(string.format("loading=%d id=%.0f car=%d speed=%.4f clock=%.4f mode=%s cine=%d paused=%d",
            loading, uid_num, car, speed, clock, mode, -1, 0))
        f:close()
    end
    if debug_now then
        write_debug(uid, vals, {veh = veh, inv = inv, loading = loading, clock = clock, mode = mode})
    end
end

function s:OnLoad()
    write_state()
end

function s:OnUpdate()
    n = n + 1
    -- Write nearly every tick: the mod reads the file every 250 ms and treats
    -- a missing update as a pause.
    if n % 2 ~= 0 then return end
    write_state()
end
