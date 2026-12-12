-- İstemci girişi: kontrolleri, feneri, ekran göstergelerini, efektleri, E göstergesini ve lobi menüsünü başlatır.
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))

local Client = script.Parent
require(Client:WaitForChild("Controls")).init()
require(Client:WaitForChild("Flashlight")).init()
require(Client:WaitForChild("Hud")).init()
require(Client:WaitForChild("Effects")).init()
require(Client:WaitForChild("Prompts")).init()
require(Client:WaitForChild("Menu")).init()
require(Client:WaitForChild("PlanView")).init()

print(`[{Config.GameName}] İstemci çalışıyor. Sürüm {Config.Version}`)
