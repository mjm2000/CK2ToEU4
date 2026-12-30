#include "../CK2ToEU4/Source/EU4World/Output/StartScreen.h"
#include "gtest/gtest.h"

namespace
{
const std::string script = "defined_text = {\n\tname = StartScreenUpLeftTitle\n\trandom = no #first\n\ttext = { a }\n}\n"
									"defined_text = {\n\tname = StartScreenUpLeftDesc\n\trandom = no\n\ttext = { b }\n}\n";
}

TEST(CK2ToEU4_StartScreenTests, countriesOfTheSaveComeFirst)
{
	const std::string trigger = "\t\ttrigger = {\n\t\t\tOR = {\n\t\t\t\ttag = ENG\n\t\t\t\ttag = FRA\n\t\t\t}\n\t\t}\n\t}\n";
	EXPECT_EQ("defined_text = {\n\tname = StartScreenUpLeftTitle\n\trandom = no #first\n"
				 "\ttext = {\n\t\tlocalisation_key = string_start_title_fallback\n" +
						trigger +
						"\ttext = { a }\n}\n"
						"defined_text = {\n\tname = StartScreenUpLeftDesc\n\trandom = no\n"
						"\ttext = {\n\t\tlocalisation_key = converter_start_screen_desc\n" +
						trigger + "\ttext = { b }\n}\n",
		 helpers::introduceCountries(script, {"FRA", "ENG"}));
}

TEST(CK2ToEU4_StartScreenTests, otherScriptsStayAsTheyAre)
{
	EXPECT_EQ(script, helpers::introduceCountries(script, {}));
	EXPECT_EQ("name = StartScreenUpLeftTitle", helpers::introduceCountries("name = StartScreenUpLeftTitle", {"FRA"}));
}
