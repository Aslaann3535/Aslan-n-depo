-- Arayüz ve efekt sesleri. Config.Sounds'taki kimlik boşsa ses çalınmaz (sesler henüz üretilmedi).
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local SoundService = game:GetService("SoundService")

local Config = require(ReplicatedStorage:WaitForChild("Shared"):WaitForChild("Config"))

local Sfx = {}

function Sfx.play(name: string, volume: number?)
	local id = Config.Sounds[name]
	if typeof(id) ~= "string" or id == "" then
		return
	end
	local sound = Instance.new("Sound")
	sound.SoundId = id
	sound.Volume = volume or 0.8
	sound.Parent = SoundService
	SoundService:PlayLocalSound(sound)
	sound.Ended:Once(function()
		sound:Destroy()
	end)
	task.delay(15, function()
		if sound.Parent then
			sound:Destroy()
		end
	end)
end

return Sfx
