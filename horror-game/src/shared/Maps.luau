-- Haritalar ve zorluklar. Haritalar sırayla açılır (order). ready = false olan harita menüde "Yakında" görünür.
local Maps = {}

export type MapInfo = {
	id: string,
	order: number,
	ready: boolean,
	name: { tr: string, en: string },
	description: { tr: string, en: string },
}

export type Difficulty = {
	id: string,
	name: { tr: string, en: string },
	maxHealth: number,
}

Maps.List = {
	{
		id = "hospital",
		order = 1,
		ready = true,
		name = { tr = "Terk Edilmiş Hastane", en = "Abandoned Hospital" },
		description = {
			tr = "Hasta koğuşu, morg, laboratuvar, bodrum ve başhekimlik.",
			en = "Patient ward, morgue, lab, basement and the chief's office.",
		},
	},
	{
		id = "asylum",
		order = 2,
		ready = false,
		name = { tr = "Akıl Hastanesi", en = "Asylum" },
		description = {
			tr = "Hücreler, tedavi odaları ve avlu. Labirent gibi.",
			en = "Cells, treatment rooms and a courtyard. Like a maze.",
		},
	},
	{
		id = "facility",
		order = 3,
		ready = false,
		name = { tr = "Yeraltı Deney Tesisi", en = "Underground Facility" },
		description = {
			tr = "13. koğuşun asıl sırrı burada.",
			en = "The real secret of Ward 13 lies here.",
		},
	},
	{
		id = "tower",
		order = 4,
		ready = false,
		name = { tr = "Çatı ve Kule", en = "Roof and Tower" },
		description = {
			tr = "Fırtınada son kaçış.",
			en = "The last escape, in a storm.",
		},
	},
} :: { MapInfo }

Maps.Difficulties = {
	{ id = "normal", name = { tr = "Normal", en = "Normal" }, maxHealth = 3 },
	{ id = "hard", name = { tr = "Zor", en = "Hard" }, maxHealth = 3 },
	{ id = "nightmare", name = { tr = "Kabus", en = "Nightmare" }, maxHealth = 1 },
} :: { Difficulty }

function Maps.get(id: string): MapInfo?
	for _, info in Maps.List do
		if info.id == id then
			return info
		end
	end
	return nil
end

function Maps.difficulty(id: string): Difficulty?
	for _, info in Maps.Difficulties do
		if info.id == id then
			return info
		end
	end
	return nil
end

return Maps
