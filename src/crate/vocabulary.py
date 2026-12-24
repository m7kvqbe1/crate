FAMILY_DISPLAY = {
    "house": "House", "techno": "Techno", "electro": "Electro", "breakbeat": "Breakbeat", "drum n bass": "Drum n Bass",
    "uk garage": "UK Garage", "dubstep": "Dubstep", "trance": "Trance", "ambient": "Ambient", "experimental": "Experimental",
    "downtempo": "Downtempo", "disco": "Disco", "funk & soul": "Funk & Soul", "jazz": "Jazz", "hip hop": "Hip Hop",
    "reggae": "Reggae", "latin": "Latin", "rock": "Rock", "pop": "Pop", "classical": "Classical",
    "folk & world": "Folk & World", "blues": "Blues", "stage & screen": "Soundtrack", "electronic": "Electronic",
}

FAMILY_HEAD = {
    "house": "style:house", "techno": "style:techno", "electro": "style:electro", "breakbeat": "style:breakbeat",
    "drum n bass": "style:drum n bass", "uk garage": "style:uk garage", "dubstep": "style:dubstep", "trance": "style:trance",
    "ambient": "style:ambient", "experimental": "style:experimental", "downtempo": "style:downtempo", "disco": "style:disco",
    "funk & soul": "genre:funk & soul", "jazz": "genre:jazz", "hip hop": "style:hip hop", "reggae": "style:reggae",
    "latin": "style:latin", "rock": "genre:rock", "pop": "genre:pop", "classical": "style:classical",
    "folk & world": "genre:folk & world", "blues": "genre:blues", "stage & screen": "genre:stage & screen",
}

FOLDER_SYNONYMS = {"breakbeat": {"breaks", "breakbeat"}, "drum n bass": {"jungle", "drum", "bass", "dnb"},
                   "hip hop": {"hip", "hop", "hip-hop", "hiphop"}, "funk & soul": {"funk", "soul", "funky", "soulful"},
                   "house": {"house", "housey"}, "techno": {"techno", "techy"}, "trance": {"trance", "trancey"},
                   "jazz": {"jazz", "jazzy"}, "disco": {"disco"}, "electro": {"electro"}, "reggae": {"reggae"},
                   "rock": {"rock"}, "latin": {"latin"}, "ambient": {"ambient"}, "experimental": {"experimental"},
                   "downtempo": {"downtempo"}, "uk garage": {"uk", "garage"}, "dubstep": {"dubstep"},
                   "classical": {"classical"}, "pop": {"pop"}, "folk & world": {"folk", "world"}, "blues": {"blues", "bluesy"}}

ELECTRONIC_FAMILY = {
    "house": "house", "deep house": "house", "tech house": "house", "tribal house": "house", "progressive house": "house",
    "garage house": "house", "ghetto house": "house", "italo house": "house", "euro house": "house", "hip-house": "house",
    "french house": "house", "beatdown": "house", "hard house": "house", "electro house": "house", "tropical house": "house",
    "techno": "techno", "deep techno": "techno", "dub techno": "techno", "minimal": "techno", "hard techno": "techno",
    "bleep": "techno", "schranz": "techno", "new beat": "techno",
    "electro": "electro", "freestyle": "electro", "ghetto": "electro", "miami bass": "electro", "electroclash": "electro",
    "breakbeat": "breakbeat", "progressive breaks": "breakbeat", "big beat": "breakbeat", "hardcore": "breakbeat",
    "drum n bass": "drum n bass", "halftime": "drum n bass",
    "uk garage": "uk garage", "speed garage": "uk garage", "bassline": "uk garage", "grime": "uk garage",
    "dubstep": "dubstep", "bass music": "dubstep",
    "trance": "trance", "progressive trance": "trance", "tech trance": "trance", "goa trance": "trance",
    "psy-trance": "trance", "hard trance": "trance",
    "ambient": "ambient", "drone": "ambient", "dark ambient": "ambient", "new age": "ambient", "berlin-school": "ambient",
    "experimental": "experimental", "abstract": "experimental", "idm": "experimental", "glitch": "experimental",
    "musique concrète": "experimental", "rhythmic noise": "experimental", "noise": "experimental",
    "sound collage": "experimental", "avantgarde": "experimental", "illbient": "experimental",
    "downtempo": "downtempo", "trip hop": "downtempo", "acid jazz": "downtempo", "future jazz": "downtempo",
    "broken beat": "downtempo", "chillwave": "downtempo", "leftfield": "downtempo",
    "disco": "disco", "nu-disco": "disco", "italo-disco": "disco", "euro-disco": "disco", "hi nrg": "disco", "boogie": "disco",
    "synth-pop": "pop", "new wave": "pop", "dance-pop": "pop", "europop": "pop",
    "hip hop": "hip hop", "latin": "latin", "reggae": "reggae", "dub": "reggae", "classical": "classical",
    "modern classical": "classical",
}

GENRE_FAMILY = {"Funk / Soul": "funk & soul", "Jazz": "jazz", "Hip Hop": "hip hop", "Reggae": "reggae", "Latin": "latin",
                "Rock": "rock", "Pop": "pop", "Classical": "classical", "Folk, World, & Country": "folk & world",
                "Blues": "blues", "Stage & Screen": "stage & screen", "Brass & Military": "folk & world"}

UNNAMED = {"electronic", "non-music", "children's"}

GENRE_DISPLAY = {"Funk / Soul": "Funk & Soul", "Folk, World, & Country": "Folk & World"}

ALIASES = {"hip-hop": "hip hop", "hip house": "hip-house"}

SYNONYMS = {
    "breaks": ("breakbeat", "Breakbeat"),
    "breakbeat": ("breakbeat", "Breakbeat"),
    "minimal techno": ("minimal", "Minimal"),
    "minimal house": ("minimal", "Minimal"),
    "microhouse": ("minimal", "Minimal"),
    "minimal": ("minimal", "Minimal"),
    "tribal": ("tribal house", "Tribal House"),
    "tribal house": ("tribal house", "Tribal House"),
    "alternative rock": ("indie rock", "Indie Rock"),
    "indie rock": ("indie rock", "Indie Rock"),
    "contemporary": ("modern classical", "Modern Classical"),
    "modern classical": ("modern classical", "Modern Classical"),
    "ghettotech": ("ghetto", "Ghetto"),
    "acid house": ("acid", "Acid"),
    "acid": ("acid", "Acid"),
    "jungle": ("drum n bass", "Drum n Bass"),
    "drum n bass": ("drum n bass", "Drum n Bass"),
}

ADJECTIVES = {
    "style:acid": ("Acid", {"house", "techno", "electro", "breakbeat", "trance"}),
    "style:minimal": ("Minimal", {"house"}),
    "style:ambient": ("Ambient", {"techno", "house", "downtempo", "experimental", "drum n bass", "dubstep", "breakbeat", "electro"}),
    "style:experimental": ("Experimental", {"techno", "ambient", "downtempo", "electro", "breakbeat", "drum n bass", "dubstep",
                                             "hip hop", "house", "rock", "jazz", "classical"}),
    "style:industrial": ("Industrial", {"techno", "experimental", "electro"}),
    "style:dub techno": ("Dubby", {"house", "ambient", "downtempo", "dubstep"}),
    "style:dub": ("Dubby", {"techno", "house", "ambient", "downtempo", "dubstep", "drum n bass"}),
    "style:tech house": ("Tech House", {"techno"}),
    "style:electro": ("Electro", {"techno", "breakbeat"}),
    "style:disco": ("Disco", {"house", "funk & soul"}),
    "style:nu-disco": ("Nu-Disco", {"house"}),
    "style:downtempo": ("Downtempo", {"ambient", "experimental", "hip hop", "house"}),
    "style:trip hop": ("Trip Hop", {"hip hop"}),
    "style:idm": ("IDM", {"techno", "electro", "ambient", "breakbeat"}),
    "style:abstract": ("Abstract", {"techno", "ambient", "hip hop"}),
    "style:drone": ("Drone", {"experimental"}),
    "style:jazz-funk": ("Jazz-Funk", {"disco", "jazz"}),
    "style:afrobeat": ("Afrobeat", {"jazz"}),
    "style:psychedelic rock": ("Psychedelic", {"funk & soul", "pop"}),
    "style:hardcore": ("Hardcore", {"techno"}),
    "style:progressive house": ("Progressive", {"trance", "breakbeat"}),
    "style:progressive breaks": ("Progressive Breaks", {"house", "techno"}),
    "style:breakbeat": ("Breakbeat", {"electro"}),
    "style:soul": ("Soulful", {"house", "downtempo", "hip hop", "disco", "jazz"}),
    "style:funk": ("Funky", {"house", "disco", "hip hop", "downtempo", "jazz"}),
    "genre:jazz": ("Jazzy", {"house", "downtempo", "hip hop", "latin", "funk & soul"}),
}

CROSSOVER = {"house": "Housey", "techno": "Techy", "trance": "Trancey", "breakbeat": "Breaky", "jazz": "Jazzy",
             "funk & soul": "Soulful", "electro": "Electro", "disco": "Disco", "ambient": "Ambient",
             "experimental": "Experimental", "downtempo": "Downtempo", "hip hop": "Hip Hop", "rock": "Rock",
             "uk garage": "UK Garage"}

CROSSOVER_OK = {  # folder family -> families it may show as a crossover adjective
    "house": {"techno", "trance", "breakbeat", "jazz", "funk & soul", "disco", "ambient", "uk garage"},
    "techno": {"house", "trance", "breakbeat", "electro", "ambient", "experimental"},
    "electro": {"techno", "house", "breakbeat", "experimental"},
    "breakbeat": {"house", "techno", "electro", "trance"},
    "trance": {"techno", "house", "breakbeat"},
    "uk garage": {"house", "breakbeat"},
    "drum n bass": {"experimental", "ambient", "breakbeat"},
    "dubstep": {"experimental", "techno", "ambient"},
    "ambient": {"techno", "experimental", "downtempo"},
    "experimental": {"techno", "ambient", "downtempo", "electro"},
    "downtempo": {"ambient", "experimental", "hip hop", "jazz", "funk & soul", "house"},
    "disco": {"house", "funk & soul"},
    "funk & soul": {"disco", "jazz", "downtempo"},
    "hip hop": {"downtempo", "jazz", "funk & soul"},
    "jazz": {"funk & soul", "latin"},
    "latin": {"jazz", "funk & soul"},
    "rock": {"pop", "experimental"},
    "pop": {"rock", "funk & soul"},
}

STEMS = {"housey": "house", "techy": "tech", "techno": "tech", "trancey": "trance", "breaky": "break", "breaks": "break",
         "breakbeat": "break", "funky": "funk", "jazzy": "jazz", "dubby": "dub", "soulful": "soul", "disco": "disco"}

ERA_DISPLAY = {1950: "50s", 1960: "60s", 1970: "70s", 1980: "80s", 1990: "90s", 2000: "00s", 2010: "2010s", 2020: "2020s"}

NOUN_MODIFIERS = frozenset({"Tech House", "Progressive Breaks", "Breaks", "Trip Hop", "Hip Hop", "Rock", "UK Garage"})
FLAVOUR = frozenset({"Housey", "Techy", "Trancey", "Breaky", "Dubby", "Jazzy", "Funky", "Soulful"})
TOKEN_FORMS = {"breaks": "breakbeat"}
COMPOUNDS = {"uk garage": "uk-garage"}
DEEP_TECH = frozenset({"style:deep house", "style:tech house"})
