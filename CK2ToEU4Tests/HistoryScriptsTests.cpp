#include "../CK2ToEU4/Source/Configuration/Configuration.h"
#include "../CK2ToEU4/Source/EU4World/Output/HistoryScripts.h"
#include "gtest/gtest.h"

TEST(CK2ToEU4_HistoryScriptsTests, extrasDefaultToOff)
{
	std::stringstream input("");
	const Configuration testConfiguration(input);

	EXPECT_FALSE(testConfiguration.getAiEvents());
	EXPECT_FALSE(testConfiguration.getHistory());
	EXPECT_FALSE(testConfiguration.getTestMod());
	EXPECT_FALSE(testConfiguration.getDividedColonies());
}

TEST(CK2ToEU4_HistoryScriptsTests, testingAloneAddsNoHistory)
{
	std::stringstream input("test_mod = \"yes\"");
	const Configuration testConfiguration(input);

	EXPECT_FALSE(testConfiguration.getHistory());
	EXPECT_TRUE(testConfiguration.getTestMod());
}

TEST(CK2ToEU4_HistoryScriptsTests, dividedColoniesAddsNoHistory)
{
	std::stringstream input("divided_colonies = \"yes\"\natlantic_colonists = \"yes\"\ntest_mod = \"yes\"");
	const Configuration testConfiguration(input);

	EXPECT_FALSE(testConfiguration.getHistory());
	EXPECT_TRUE(testConfiguration.getDividedColonies());
	EXPECT_TRUE(testConfiguration.getAtlanticColonists());
}

TEST(CK2ToEU4_HistoryScriptsTests, anyExtraAddsHistory)
{
	for (const std::string option: {"ai_events", "old_realms", "great_rivalry", "history_missions", "history_decisions"})
	{
		std::stringstream input(option + " = \"yes\"");
		const Configuration testConfiguration(input);
		EXPECT_TRUE(testConfiguration.getHistory()) << option;
		EXPECT_EQ(option == "ai_events", testConfiguration.getAiEvents());
	}
}

TEST(CK2ToEU4_HistoryScriptsTests, quotesInThePromptAreTamedAndNothingElseIs)
{
	EXPECT_EQ("a = \"1\"\nai_prompt = \"a 'dark' age\"\nb = \"2\"\n",
		 helpers::tamePrompt("a = \"1\"\nai_prompt = \"a \"dark\" age\"\nb = \"2\"\n"));
	EXPECT_EQ("ai_prompt = \"\"", helpers::tamePrompt("ai_prompt = \"\""));
	EXPECT_EQ("ai_prompt = ", helpers::tamePrompt("ai_prompt = "));
	EXPECT_EQ("", helpers::tamePrompt(""));
}

TEST(CK2ToEU4_HistoryScriptsTests, jsonIsEscaped)
{
	EXPECT_EQ("\"a \\\"b\\\" \\\\ \\u000a\"", helpers::asJson("a \"b\" \\ \n"));
}
