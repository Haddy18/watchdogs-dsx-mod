-- watchdogs-dsx state probe for NexusTools (Watch Dogs 1).
-- Runs on every update tick inside the game world and writes
-- %LOCALAPPDATA%\watchdogs-state.txt, the file read by dinput8.dll.
-- Edit STATE_FILE if your LOCALAPPDATA is not the usual one.

local STATE_FILE = (os.getenv("LOCALAPPDATA") or "C:\\Users\\Public") .. "\\watchdogs-state.txt"

local s = Script("watchdogs_dsx_state")
local n = 0

local function call(f, d)
    local ok, v = pcall(f)
    if ok and type(v) == "number" then return v end
    return d
end

local function write_state()
    local loading = call(IsLoadingScreenDisplayed, 0)
    local id = call(GetLocalPlayerEntityId, -1)
    local car, speed, clock, paused, cine = 0, 0, 0, 0, -1
    local mode = "-"
    if loading == 0 and id > 0 and id < 1e18 then
        local veh = call(function() return GetCurrentVehicleEntityId(id) end, -1)
        if veh > 0 and veh < 1e18 then car = 1 end
        speed = call(function() return GetVehicleSpeed(id) end, 0)
        paused = call(function() return IsMoveableEntityPaused(id) end, 0)
        clock = call(GetGameTime, 0)
        local ok, m = pcall(GetCurrentGameModeName)
        if ok and type(m) == "string" and m ~= "" then mode = m end
        cine = call(IsNarrativePlayingInTheQueue, -1)
    end
    local f = io.open(STATE_FILE, "w")
    if not f then return end
    f:write(string.format("loading=%d id=%.0f car=%d speed=%.4f clock=%.4f mode=%s cine=%d paused=%d",
        loading, id, car, speed, clock, mode, cine, paused))
    f:close()
end

function s:OnLoad()
    write_state()
end

function s:OnUpdate()
    n = n + 1
    if n % 10 ~= 0 then return end
    write_state()
end
