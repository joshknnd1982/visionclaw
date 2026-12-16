# Copyright (C) 2026 Josh Kennedy
# This file is licensed under the GNU General Public License, version 2 or later.
# See LICENSE for the full terms.

# VisionClaw - Unsloth's dynamic quants of the models VisionClaw offers, as data: written by
# tools/read_unsloth_quants.py from Hugging Face's own API (/api/models/<repo>/revision/<rev>?blobs=true) on 2026-12-15.
# Never edit it by hand: run the tool again. Every file is at the revision the catalog pins for its repository, with
# its size and SHA-256, which the download checks. claw/catalog.py builds an entry of each quant (docs/PLAN-unsloth.md).
# No NVDA dependencies.

READ = "2026-12-15"
# The quants, smallest first.
LADDER = ('UD-Q2_K_XL', 'UD-Q3_K_XL', 'UD-Q4_K_XL', 'UD-Q5_K_XL', 'UD-Q6_K_XL', 'UD-Q8_K_XL')
# {the catalog's folder for the model: (Unsloth's repository, revision, {quant: [(folder in the repository, file name,
#   size, SHA-256, read from the disk as it is needed)]})}
QUANTS = {
	"qwen3.5-0.8b": ("unsloth/Qwen3.5-0.8B-GGUF", "6ab461498e2023f6e3c1baea90a8f0fe38ab64d0", {
		"UD-Q2_K_XL": [
			("", "Qwen3.5-0.8B-UD-Q2_K_XL.gguf", 417718528, "8d992fef3b0bd269eb4ef2ed492b2b02f9027a055d6a764b700f4092593c9909", False),
		],
		"UD-Q3_K_XL": [
			("", "Qwen3.5-0.8B-UD-Q3_K_XL.gguf", 492216576, "30a1353e67c9795e375dac8a19d25429ace0ec2b6ca55436406ee02d2603a218", False),
		],
		"UD-Q4_K_XL": [
			("", "Qwen3.5-0.8B-UD-Q4_K_XL.gguf", 558772480, "3177ebd67afe4438374da19e690bc1b98756f7e0fea9240e1be404336156a7b5", False),
		],
		"UD-Q5_K_XL": [
			("", "Qwen3.5-0.8B-UD-Q5_K_XL.gguf", 606585088, "299824f81e5a1d84bf49db6b603b1c002a4e910c6e9f242a504ddc51e758ee0e", False),
		],
		"UD-Q6_K_XL": [
			("", "Qwen3.5-0.8B-UD-Q6_K_XL.gguf", 771092736, "8f0cb1e8e058e45c7d9676fcd4da2f08eb62ff537da747a6ffc7157c1f6a5684", False),
		],
		"UD-Q8_K_XL": [
			("", "Qwen3.5-0.8B-UD-Q8_K_XL.gguf", 1186443520, "167183aecc0735359970e977c21a88c7d69112be06aa5d2df27c0d2a23662805", False),
		],
	}),
	"qwen3.5-2b": ("unsloth/Qwen3.5-2B-GGUF", "f6d5376be1edb4d416d56da11e5397a961aca8ae", {
		"UD-Q2_K_XL": [
			("", "Qwen3.5-2B-UD-Q2_K_XL.gguf", 966533376, "dbcf28421dece9c86884f9da5a2291c8214be7920623f1fcb663ed8f58b38ccb", False),
		],
		"UD-Q3_K_XL": [
			("", "Qwen3.5-2B-UD-Q3_K_XL.gguf", 1159274752, "d34e1271b7ca784d739b2b7e804bac391d7b6471e695d88e8c79eae0df032263", False),
		],
		"UD-Q4_K_XL": [
			("", "Qwen3.5-2B-UD-Q4_K_XL.gguf", 1339752704, "0af96165ea615bea39a04118d63f0b6d35908aea850ee4a51aa6151d851b8b35", False),
		],
		"UD-Q5_K_XL": [
			("", "Qwen3.5-2B-UD-Q5_K_XL.gguf", 1466687744, "67bff9774bc55e44af2eee3c448dc054478b45c0607858fc6df5b336b55f36f4", False),
		],
		"UD-Q6_K_XL": [
			("", "Qwen3.5-2B-UD-Q6_K_XL.gguf", 1864483072, "2f956e57c27b3f257916825d9d3bc174269f3df9c6fcf87a64da666c0e7a518a", False),
		],
		"UD-Q8_K_XL": [
			("", "Qwen3.5-2B-UD-Q8_K_XL.gguf", 2834940160, "a53988df91157d78acaf3c95e22db179d13f6236061bdb86576494dc99b1bc3b", False),
		],
	}),
	"qwen3.5-4b": ("unsloth/Qwen3.5-4B-GGUF", "e87f176479d0855a907a41277aca2f8ee7a09523", {
		"UD-Q2_K_XL": [
			("", "Qwen3.5-4B-UD-Q2_K_XL.gguf", 1940825248, "79aa0b583c888976013002f66b9f617070d91cf8de6a09dc775983640ac59463", False),
		],
		"UD-Q3_K_XL": [
			("", "Qwen3.5-4B-UD-Q3_K_XL.gguf", 2436420768, "1874727e4bb6ac23fd0cd134ac6562d2759fe44f37fa68c55197b36526da4e37", False),
		],
		"UD-Q4_K_XL": [
			("", "Qwen3.5-4B-UD-Q4_K_XL.gguf", 2912109728, "b252c5610a42ca82d20fe2a12813e9d069eed89292907e26c783eeb0bc961bc7", False),
		],
		"UD-Q5_K_XL": [
			("", "Qwen3.5-4B-UD-Q5_K_XL.gguf", 3250869408, "b4c36a8e14a80c21bcab5a067ce342b2e70e28f60b4aa95ad12203fa17b87426", False),
		],
		"UD-Q6_K_XL": [
			("", "Qwen3.5-4B-UD-Q6_K_XL.gguf", 4145548448, "87f58d94410b81429268d8389a3d686e6c6bffecf7852772720fbea059cbbb9d", False),
		],
		"UD-Q8_K_XL": [
			("", "Qwen3.5-4B-UD-Q8_K_XL.gguf", 5952048288, "e786a3c6570474c3885199bfb5adc54325aa7521a314e10b0aaefe16a54ba42f", False),
		],
	}),
	"qwen3.5-9b": ("unsloth/Qwen3.5-9B-GGUF", "3885219b6810b007914f3a7950a8d1b469d598a5", {
		"UD-Q2_K_XL": [
			("", "Qwen3.5-9B-UD-Q2_K_XL.gguf", 4121781472, "fcea605227c939525a4145349a082f603d7e5df639be3d88b7aa1e883517552c", False),
		],
		"UD-Q3_K_XL": [
			("", "Qwen3.5-9B-UD-Q3_K_XL.gguf", 5053834464, "aae0879e1be99ce93f0d56217f8185a399e25ad68a8ebbc095f362706283062f", False),
		],
		"UD-Q4_K_XL": [
			("", "Qwen3.5-9B-UD-Q4_K_XL.gguf", 5966095584, "6f5d30666c2d8ae16a306e616d95341dcf3cc46810df84d7e6f5a7d1e4c1b293", False),
		],
		"UD-Q5_K_XL": [
			("", "Qwen3.5-9B-UD-Q5_K_XL.gguf", 6743680224, "96cf42ddb97f9572410a72b9ed6f2299b1e887ee08da4c2a6c01e897cfa9f673", False),
		],
		"UD-Q6_K_XL": [
			("", "Qwen3.5-9B-UD-Q6_K_XL.gguf", 8756929760, "33b0050fb9c19abcf815647a78464dad959a06dadaecb0b96af798669f9074d4", False),
		],
		"UD-Q8_K_XL": [
			("", "Qwen3.5-9B-UD-Q8_K_XL.gguf", 12974040288, "2c4e08e0e72c68d8c1835a26f5be4075894df9ea5be9cc20a246517afd6a0cb6", False),
		],
	}),
	"qwen3-14b": ("unsloth/Qwen3-14B-GGUF", "a04a82c4739b3ef5fa6da7d10261db2c67dd1985", {
		"UD-Q2_K_XL": [
			("", "Qwen3-14B-UD-Q2_K_XL.gguf", 6067584384, "6abefcfb88de4157acc6109a711af65fdb5a6da2a77a1ac91bdada2ded22fd49", False),
		],
		"UD-Q3_K_XL": [
			("", "Qwen3-14B-UD-Q3_K_XL.gguf", 7593917824, "46b8c8a3fda3de374f465be47176c956e44c7ef56ceddf6aa8bafddb1c73d5b6", False),
		],
		"UD-Q4_K_XL": [
			("", "Qwen3-14B-UD-Q4_K_XL.gguf", 9159818624, "7f371adeaaf51dc97da927c61e6573e75e3ea33d76ec09dddb8cad00d0d5b6cb", False),
		],
		"UD-Q5_K_XL": [
			("", "Qwen3-14B-UD-Q5_K_XL.gguf", 10546437504, "f62da26805a70d9963400ca6160843c82e1aaadc714da8b299d0a676676741b8", False),
		],
		"UD-Q6_K_XL": [
			("", "Qwen3-14B-UD-Q6_K_XL.gguf", 13285990784, "83e7dcec42952a4ed6e092977c587a9ab8d528d52d0db481df6d694d5181811b", False),
		],
		"UD-Q8_K_XL": [
			("", "Qwen3-14B-UD-Q8_K_XL.gguf", 18754560384, "2da4750f82103624cbc6f831a5907628670c9b2ba59c4d57e59186c19860f4b3", False),
		],
	}),
	"qwen3-vl-30b-a3b": ("unsloth/Qwen3-VL-30B-A3B-Instruct-GGUF", "0af19e7479857aa7f3246466a4ad16c7e7299639", {
		"UD-Q2_K_XL": [
			("", "Qwen3-VL-30B-A3B-Instruct-UD-Q2_K_XL.gguf", 11787540192, "adfc0326b911ba10f91c8cfc8d1119295acbdd207c4333620ff490c147a0728b", False),
		],
		"UD-Q3_K_XL": [
			("", "Qwen3-VL-30B-A3B-Instruct-UD-Q3_K_XL.gguf", 13833049824, "0f5879b6329dc4bf791d89e95b54fdf14d24aec32444f5965599c3beb5979658", False),
		],
		"UD-Q4_K_XL": [
			("", "Qwen3-VL-30B-A3B-Instruct-UD-Q4_K_XL.gguf", 17715664608, "9874db2e146b4a1322086667172a96f36061ee950f1b45939ac46a2e25e1aeb0", False),
		],
		"UD-Q5_K_XL": [
			("", "Qwen3-VL-30B-A3B-Instruct-UD-Q5_K_XL.gguf", 21740304096, "96364fdac2945edc0a26482a331258e01fb893bcec1aaa39f4247d9b81556617", False),
		],
		"UD-Q6_K_XL": [
			("", "Qwen3-VL-30B-A3B-Instruct-UD-Q6_K_XL.gguf", 26340327136, "54881e00e0f7a064c276b7224227fb402f15fd0d87d43bb33b8100b00347fe91", False),
		],
		"UD-Q8_K_XL": [
			("", "Qwen3-VL-30B-A3B-Instruct-UD-Q8_K_XL.gguf", 35989946080, "976c2619ed16895d391ebb15ba75c863a4f5a1d9fdbca0370477e35525e2ebc7", False),
		],
	}),
	"qwen3-coder-30b-a3b": ("unsloth/Qwen3-Coder-30B-A3B-Instruct-GGUF", "b17cb02dd882d5b6ab62fc777ad2995f19668350", {
		"UD-Q2_K_XL": [
			("", "Qwen3-Coder-30B-A3B-Instruct-UD-Q2_K_XL.gguf", 11788590240, "3dee4686d756e8842aec638c5725666c76584edce76d71088732b52d2c5d7a45", False),
		],
		"UD-Q3_K_XL": [
			("", "Qwen3-Coder-30B-A3B-Instruct-UD-Q3_K_XL.gguf", 13806312608, "69cd7578d77dffc0b17e34bad9ef998d08ae0e20ccceef21bad4e7eb3d8c553b", False),
		],
		"UD-Q4_K_XL": [
			("", "Qwen3-Coder-30B-A3B-Instruct-UD-Q4_K_XL.gguf", 17665334432, "2841aa314d916434860cfb8990347528dcdfe5c350dbcb9d1461dbee88ff2533", False),
		],
		"UD-Q5_K_XL": [
			("", "Qwen3-Coder-30B-A3B-Instruct-UD-Q5_K_XL.gguf", 21740305568, "eb331a4eee8eb6b5a8eb25f44f96f45c71b8d10f553c0a456190dd590a7ef77d", False),
		],
		"UD-Q6_K_XL": [
			("", "Qwen3-Coder-30B-A3B-Instruct-UD-Q6_K_XL.gguf", 26340328608, "b09fcc58fd27cd43dacdf6840c5829125c8ed9463b2a386ce2667395b1292f63", False),
		],
		"UD-Q8_K_XL": [
			("", "Qwen3-Coder-30B-A3B-Instruct-UD-Q8_K_XL.gguf", 35989947552, "c867adc2a5f823ce64f5aa0717af3c4b660959c3f16c23c5f70f7bf8ba795e28", False),
		],
	}),
	"qwen3.5-35b-a3b": ("unsloth/Qwen3.5-35B-A3B-GGUF", "bc014a17be43adabd7066b7a86075ff935c6a4e2", {
		"UD-Q2_K_XL": [
			("", "Qwen3.5-35B-A3B-UD-Q2_K_XL.gguf", 12156754560, "855b8d11f4b52e7ea4b9eeea2fbe3555c4d96d5b7b74702b6144810db3e77270", False),
		],
		"UD-Q3_K_XL": [
			("", "Qwen3.5-35B-A3B-UD-Q3_K_XL.gguf", 16601176704, "fef37f41877128b0c82195c5cd173ca0e02394f48c7667dbf96172fa300fc945", False),
		],
		"UD-Q4_K_XL": [
			("", "Qwen3.5-35B-A3B-UD-Q4_K_XL.gguf", 22241950336, "1b0ac637dfa092bbba2793977db9485a40c4f8b42df5fe342f0076d61b66ae83", False),
		],
		"UD-Q5_K_XL": [
			("", "Qwen3.5-35B-A3B-UD-Q5_K_XL.gguf", 26385922688, "fa35af22dd694b8146bfb990c1227d834ee8ab83a4b91772105a14a9e09fde3d", False),
		],
		"UD-Q6_K_XL": [
			("", "Qwen3.5-35B-A3B-UD-Q6_K_XL.gguf", 32071842432, "c5cd54592ac3a1fc20340841e57769ce8d0b685bb39d7879ab657f301c17155d", False),
		],
	}),
	"qwen3.6-35b-a3b": ("unsloth/Qwen3.6-35B-A3B-GGUF", "a483e9e6cbd595906af30beda3187c2663a1118c", {
		"UD-Q2_K_XL": [
			("", "Qwen3.6-35B-A3B-UD-Q2_K_XL.gguf", 12290628576, "96b9c0af5c77a4ecaabe3983175112b5ece763261c1ece12b2494b692a70dad7", False),
		],
		"UD-Q3_K_XL": [
			("", "Qwen3.6-35B-A3B-UD-Q3_K_XL.gguf", 16845511648, "a832b9689925f1bd335bbe985cdfb06c36bf2cf268f4f8f6eceafa3ceb515617", False),
		],
		"UD-Q4_K_XL": [
			("", "Qwen3.6-35B-A3B-UD-Q4_K_XL.gguf", 22360456160, "707a55a8a4397ecde44de0c499d3e68c1ad1d240d1da65826b4949d1043f4450", False),
		],
		"UD-Q5_K_XL": [
			("", "Qwen3.6-35B-A3B-UD-Q5_K_XL.gguf", 26592508896, "25233af7642e3a91bd52cc4aeefdbd4a117479088e06cf1aea5b6bedb443c506", False),
		],
		"UD-Q6_K_XL": [
			("", "Qwen3.6-35B-A3B-UD-Q6_K_XL.gguf", 31843777504, "f6b6c6d5cfa6f00d964eeb7add28eb14ce7481734d506b90681007678cd2c484", False),
		],
		"UD-Q8_K_XL": [
			("", "Qwen3.6-35B-A3B-UD-Q8_K_XL.gguf", 38451182560, "b762215c5f507f4865df4ac3d1afa803828afa41e05ecac3fac431a67bbd88e8", False),
		],
	}),
	"qwen4-35b-a3b": ("unsloth/Qwen4-35B-A3B-GGUF", "85a51187d937d87d799be9a10fa30732ee31432c", {
		"UD-Q2_K_XL": [
			("UD-Q2_K_XL", "Qwen4-35B-A3B-UD-Q2_K_XL-00001-of-00002.gguf", 16161538144, "3f2281d1735242bfc7d44d28f151e54a3b3d963c2796b320a2621eca7ef0f75a", False),
			("UD-Q2_K_XL", "Qwen4-35B-A3B-UD-Q2_K_XL-00002-of-00002.gguf", 11520258240, "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4", True),
		],
		"UD-Q3_K_XL": [
			("UD-Q3_K_XL", "Qwen4-35B-A3B-UD-Q3_K_XL-00001-of-00002.gguf", 19360743520, "3ecae346a732f093669d01389afa4f2c3a2cf5cc0642a4fc58e4cc2733050967", False),
			("UD-Q3_K_XL", "Qwen4-35B-A3B-UD-Q3_K_XL-00002-of-00002.gguf", 11520258240, "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4", True),
		],
		"UD-Q4_K_XL": [
			("UD-Q4_K_XL", "Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf", 24719106144, "c70ce391c1a6bb464837e52c5c5648292cb48b7ab38fb01b2238ed0676b97cb8", False),
			("UD-Q4_K_XL", "Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf", 11520258240, "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4", True),
		],
		"UD-Q5_K_XL": [
			("UD-Q5_K_XL", "Qwen4-35B-A3B-UD-Q5_K_XL-00001-of-00002.gguf", 27838636640, "763bd7a23d043d632ed6b98554fd29d9dfd9d2e89634c6bb805ddf1a3a4c954a", False),
			("UD-Q5_K_XL", "Qwen4-35B-A3B-UD-Q5_K_XL-00002-of-00002.gguf", 15360344256, "936673997e4764f046df6db5b59875c26b2b7cd0dfeb4e369458b02bb9c2f25e", True),
		],
		"UD-Q6_K_XL": [
			("UD-Q6_K_XL", "Qwen4-35B-A3B-UD-Q6_K_XL-00001-of-00002.gguf", 30450999392, "078773c03d4bbedf5461189204de507bb064c3b6e4cfab6b5b3a24a6d53e7b8d", False),
			("UD-Q6_K_XL", "Qwen4-35B-A3B-UD-Q6_K_XL-00002-of-00002.gguf", 21760487616, "537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e", True),
		],
		"UD-Q8_K_XL": [
			("UD-Q8_K_XL", "Qwen4-35B-A3B-UD-Q8_K_XL-00001-of-00002.gguf", 40530169952, "fd55f4db710a8b485d1cbc9fdf251e3e66291c23b97c7215cd97f327687fa9c7", False),
			("UD-Q8_K_XL", "Qwen4-35B-A3B-UD-Q8_K_XL-00002-of-00002.gguf", 21760487616, "537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e", True),
		],
	}),
	"gemma-4-e2b": ("unsloth/gemma-4-E2B-it-GGUF", "0314792d7f1f7e229411f620751375812bb9faf2", {
		"UD-Q2_K_XL": [
			("", "gemma-4-E2B-it-UD-Q2_K_XL.gguf", 2403614816, "2bfeb49803da8db274b3fbac3c1d471903be64d382c237c6f509ccaa9cc141a2", False),
		],
		"UD-Q3_K_XL": [
			("", "gemma-4-E2B-it-UD-Q3_K_XL.gguf", 2923782240, "5b31419a03610fb8d8e80b3cd1e27e2898c601c71ca7d2637076b870d0e6dfd1", False),
		],
		"UD-Q4_K_XL": [
			("", "gemma-4-E2B-it-UD-Q4_K_XL.gguf", 3184496736, "b52f438017efaec5debf1c0d8be690571e212a07c312f1102bbce927258cfc32", False),
		],
		"UD-Q5_K_XL": [
			("", "gemma-4-E2B-it-UD-Q5_K_XL.gguf", 4294176864, "47c7dd43f7223dd4cf8bfa5fe73b4eaaa9e91f286d7b29e7a60e9b747e7a2b63", False),
		],
		"UD-Q6_K_XL": [
			("", "gemma-4-E2B-it-UD-Q6_K_XL.gguf", 4710088800, "ae15474bc78f68c6a44bd17cad32f672b9501d90c4a0eed2fceeb6878ed530c5", False),
		],
		"UD-Q8_K_XL": [
			("", "gemma-4-E2B-it-UD-Q8_K_XL.gguf", 5282807904, "ea689103802cf7edb3b3e7d606f96ee649d7e693d1bfb23a9ab507005dae4b8b", False),
		],
	}),
	"gemma-4-e4b": ("unsloth/gemma-4-E4B-it-GGUF", "bfc15c382204943c3a8fff0c750b94ae2364d7a3", {
		"UD-Q2_K_XL": [
			("", "gemma-4-E4B-it-UD-Q2_K_XL.gguf", 3757419648, "cc92186419be169e992a1df01978828a0d4cf3a5962379ff403c8d55f6faff78", False),
		],
		"UD-Q3_K_XL": [
			("", "gemma-4-E4B-it-UD-Q3_K_XL.gguf", 4588440704, "7558880ee42b79ab732481bd7250e85c41d9ef044b22634b8a912eb184224009", False),
		],
		"UD-Q4_K_XL": [
			("", "gemma-4-E4B-it-UD-Q4_K_XL.gguf", 5126306944, "3cf61de12daa015ee0f7b68e7b7c541405bf220e1e942bad8b47cab827d7df80", False),
		],
		"UD-Q5_K_XL": [
			("", "gemma-4-E4B-it-UD-Q5_K_XL.gguf", 6656154752, "9940a3eedd3dca186b09b1586006dafb1cc408c3fc53e73c313e48c0e3267825", False),
		],
		"UD-Q6_K_XL": [
			("", "gemma-4-E4B-it-UD-Q6_K_XL.gguf", 7457762432, "17b9c459b28b420ce20d75bcfc329db4fac1343792a964c3ae2e2680ce768932", False),
		],
		"UD-Q8_K_XL": [
			("", "gemma-4-E4B-it-UD-Q8_K_XL.gguf", 8711507072, "21a5e0f214eb1055bc34602e62fe46254756ee3f3698abab6fe0607203359dff", False),
		],
	}),
	"gemma-4-12b": ("unsloth/gemma-4-12b-it-GGUF", "fc034cfff751157913579611efad8462ac1be606", {
		"UD-Q2_K_XL": [
			("", "gemma-4-12b-it-UD-Q2_K_XL.gguf", 4661419840, "aa6e1ccf5cd1c5340c4786f0bda2478181327f14aba2359e51e455d02c90bff3", False),
		],
		"UD-Q3_K_XL": [
			("", "gemma-4-12b-it-UD-Q3_K_XL.gguf", 6022684480, "30adc491834f9e57625331b5ae2a51d59a817458d6d9406eca4fd71ff88b9295", False),
		],
		"UD-Q4_K_XL": [
			("", "gemma-4-12b-it-UD-Q4_K_XL.gguf", 7366423360, "90fd944d227e9d9b68e7e2c7d5b57b79d4c66ed521b0919fbbd932cf834f6f8e", False),
		],
		"UD-Q5_K_XL": [
			("", "gemma-4-12b-it-UD-Q5_K_XL.gguf", 8606021440, "d9d55dbb17c73cf274cc1e701a1564a5b35ec03ffde474e7c6c93c3562d8d825", False),
		],
		"UD-Q6_K_XL": [
			("", "gemma-4-12b-it-UD-Q6_K_XL.gguf", 10685012800, "70d04059c74be85c5e709921f05acac412b8b8f24f3ee7dd07e91ddc5f4d4de8", False),
		],
		"UD-Q8_K_XL": [
			("", "gemma-4-12b-it-UD-Q8_K_XL.gguf", 13637327680, "a6ba22cbee602e69cb27c88bc73768db0ee4bda60831898e6db8cb1856e4162a", False),
		],
	}),
	"gemma-4-26b-a4b": ("unsloth/gemma-4-26B-A4B-it-GGUF", "c099eb48e663fd284577b04978a94ffccb261841", {
		"UD-Q2_K_XL": [
			("", "gemma-4-26B-A4B-it-UD-Q2_K_XL.gguf", 10546934240, "2a1d26dfe6ea00a467940a5728316af6edb366bbdba950d65b85d232392fb658", False),
		],
		"UD-Q3_K_XL": [
			("", "gemma-4-26B-A4B-it-UD-Q3_K_XL.gguf", 12907280096, "90a918830420e6a36e01c0d219e563f1d0ca7f223dffd90ad4e02ef4f3253fde", False),
		],
		"UD-Q4_K_XL": [
			("", "gemma-4-26B-A4B-it-UD-Q4_K_XL.gguf", 17010980576, "ef728c8e0c337fd1067b947af006e38a9ef2419e56feced4fd29b4bf0636e30c", False),
		],
		"UD-Q5_K_XL": [
			("", "gemma-4-26B-A4B-it-UD-Q5_K_XL.gguf", 21217769184, "d7553b64566bcb0b8b7d712e12e80213f3f02e756ab17099628925ce2e39e597", False),
		],
		"UD-Q6_K_XL": [
			("", "gemma-4-26B-A4B-it-UD-Q6_K_XL.gguf", 23295391456, "b01ee10a1423c17f9c4384f1fc569726b8782c5403557ff138ceb9468ca49d6b", False),
		],
		"UD-Q8_K_XL": [
			("", "gemma-4-26B-A4B-it-UD-Q8_K_XL.gguf", 27636232928, "d4bf9791d727d7b88aeea89aba309c68086a4d51cf337047c4e51dde7e243058", False),
		],
	}),
	"gemma-4-31b": ("unsloth/gemma-4-31B-it-GGUF", "c1ac76e99d5513b141e8adde7288b85c3f9c32ec", {
		"UD-Q2_K_XL": [
			("", "gemma-4-31B-it-UD-Q2_K_XL.gguf", 11774991296, "3c0f374d3bc5d3d8c26adf27535354404f144922cecb8c57d7967647d56f17f3", False),
		],
		"UD-Q3_K_XL": [
			("", "gemma-4-31B-it-UD-Q3_K_XL.gguf", 15380222912, "73f1de2bde15da19362e5760febc01cd31e4e72f5c29561b7ead63ee2a28c716", False),
		],
		"UD-Q4_K_XL": [
			("", "gemma-4-31B-it-UD-Q4_K_XL.gguf", 18822970304, "9e92cb6236044c6a9870af406029c74a76e0571c157a6f95df724dcc8c7a1575", False),
		],
		"UD-Q5_K_XL": [
			("", "gemma-4-31B-it-UD-Q5_K_XL.gguf", 21890429888, "abd37a1692ed4a6e7387a886cce871a8d4205359ce098de43f144146cf6455a3", False),
		],
		"UD-Q6_K_XL": [
			("", "gemma-4-31B-it-UD-Q6_K_XL.gguf", 27521338304, "7f56eb37d53b0435ed154cbd647704b920488b38cd0684882766cf9a0cf0517f", False),
		],
		"UD-Q8_K_XL": [
			("", "gemma-4-31B-it-UD-Q8_K_XL.gguf", 35020041152, "d1808aea1320e2d1cd0296fbda97b2d2a889cf49a8b212f9eee8b21979e73190", False),
		],
	}),
}
# Abliterations other publishers made into Unsloth's dynamic quants, each publisher with the owner's yes of 2026-12-15
# (docs/PLAN-unsloth.md, section 6): {the catalog's folder: (repository, revision, vision projector as (name, size,
#   SHA-256) or None, {quant: [files as above]})}. A folder of a built-in abliterated model adds its quants to it.
ABLITERATED = {
	"qwen4-35b-a3b-abliterated-gbuzhf": ("gbuzhf/Qwen4-35B-A3B-UD-Q4_K_XL-abliterated-GGUF", "25b28d1db1dee872579b159b2768abfe34def778", ('mmproj-F16.gguf', 899283200, '3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6'), {
		"UD-Q4_K_XL": [
			("", "Qwen4-35B-A3B-UD-Q4_K_XL-ablit-00001-of-00002.gguf", 24719106144, "9185f9a8b7287fb7dee6b680029ac1fcf91bfef9519ad51809663629011b5477", False),
			("", "Qwen4-35B-A3B-UD-Q4_K_XL-ablit-00002-of-00002.gguf", 11520258240, "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4", True),
		],
	}),
	"qwen4-35b-a3b-abliterated-qwara": ("Qwara/Qwen4-35B-A3B-Unsloth-abliterated-GGUF", "987ba302abee8db97868336d394f06eb517776a1", ('mmproj-F16.gguf', 899283200, '3805de49141d2695d7d399ec67766b9f9d9b5f7b00050c1f3e78b3793be77ac6'), {
		"Q4_K_M": [
			("", "Qwen4-35B-A3B-UD-Q4_K_M-abliterated-00001-of-00002.gguf", 23664328800, "5df262e43d7f198698bad5e84b41959eaa2b5f0a2328f5b9692455a32f2e0b88", False),
			("", "Qwen4-35B-A3B-UD-Q4_K_M-abliterated-00002-of-00002.gguf", 11520258240, "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4", True),
		],
		"UD-Q3_K_XL": [
			("", "Qwen4-35B-A3B-UD-Q3_K_XL-abliterated-00001-of-00002.gguf", 19360743520, "5513f80026b7830995699ac3946be1849e7148e904a667d50406ccc0c591c648", False),
			("", "Qwen4-35B-A3B-UD-Q3_K_XL-abliterated-00002-of-00002.gguf", 11520258240, "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4", True),
		],
	}),
	"gemma-4-31b-abliterated": ("groxaxo/Huihui-gemma-4-31B-it-abliterated-v2-GGUF", "fec18d4a0082e9b086c686551f3108af07608c2f", None, {
		"UD-Q2_K_XL": [
			("", "Huihui-gemma-4-31B-it-abliterated-v2-UD-Q2_K_XL.gguf", 11774984224, "19e15e4ed7fe71f6d96709de8a2d41207fe550c9b8f1f5886c86f6e11eed052e", False),
		],
		"UD-Q3_K_XL": [
			("", "Huihui-gemma-4-31B-it-abliterated-v2-UD-Q3_K_XL.gguf", 15322413088, "37c09d681586820a51ab49a772db03b5f594177ad1e06b346a8fe98843c83bc8", False),
		],
		"UD-Q4_K_XL": [
			("", "Huihui-gemma-4-31B-it-abliterated-v2-UD-Q4_K_XL.gguf", 19184488480, "2ea2bc1564e09efe24d4426f7940fc9601e203da53f50d41428ae88ca3e4ffef", False),
		],
		"UD-Q5_K_XL": [
			("", "Huihui-gemma-4-31B-it-abliterated-v2-UD-Q5_K_XL.gguf", 22153631776, "b53e5527285963cda0c450ee2ce200e4e541b45adb8f1ae93da79d1211dd91b3", False),
		],
		"UD-Q6_K_XL": [
			("", "Huihui-gemma-4-31B-it-abliterated-v2-UD-Q6_K_XL.gguf", 27521331232, "c292992263d7780a380d49c6a504138dfb83f1733b040eef0cbabfea1811eb4d", False),
		],
		"UD-Q8_K_XL": [
			("", "Huihui-gemma-4-31B-it-abliterated-v2-UD-Q8_K_XL.gguf", 35020034080, "65ce1d6b3d20142e27737c32cf3543c649ef6dbdb3eb350568d73807edacd538", False),
		],
	}),
}
