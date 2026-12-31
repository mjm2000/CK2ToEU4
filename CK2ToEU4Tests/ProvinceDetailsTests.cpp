#include "../CK2ToEU4/Source/EU4World/Province/ProvinceDetails.h"
#include "gtest/gtest.h"
#include <sstream>

TEST(EU4World_ProvinceDetailsTests, ownerFrom1444BlockIsUsed)
{
	std::stringstream input;
	input << "culture = sumatran\nbase_tax = 3\nadd_core = PSA\n";
	input << "1444.1.1 = {\n\towner = PLB\n\tcontroller = PLB\n\tadd_core = PLB\n\tremove_core = PSA\n\tis_city = yes\n}\n";
	input << "1500.1.1 = { owner = POR culture = portugese }\n";
	input << "base_manpower = 2\n";
	const EU4::ProvinceDetails details(input);

	EXPECT_EQ("PLB", details.owner);
	EXPECT_EQ("PLB", details.controller);
	EXPECT_EQ(std::set<std::string>{"PLB"}, details.cores);
	EXPECT_TRUE(details.isCity);
	EXPECT_EQ("sumatran", details.culture); // later blocks stay ignored
	EXPECT_EQ(3, details.baseTax);
	EXPECT_EQ(2, details.baseManpower); // and what follows the block is still read
}

TEST(EU4World_ProvinceDetailsTests, tribalOwnerFrom1444BlockIsUsed)
{
	std::stringstream input;
	input << "native_size = 5\n1444.1.1 = { tribal_owner = WCR }\n";
	const EU4::ProvinceDetails details(input);

	EXPECT_EQ("WCR", details.tribalOwner);
	EXPECT_TRUE(details.owner.empty());
	EXPECT_EQ(5, details.nativeSize);
}

TEST(EU4World_ProvinceDetailsTests, revoltInsideABlockDoesNotEndItEarly)
{
	std::stringstream input;
	input << "1441.1.1 = { controller = REB revolt = { type = nationalist_rebels size = 2 } owner = SMB }\nbase_tax = 4\n";
	const EU4::ProvinceDetails details(input);

	EXPECT_EQ("SMB", details.owner);
	EXPECT_EQ(4, details.baseTax);
}
