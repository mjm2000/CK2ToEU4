#include "../../../CK2ToEU4/Source/Mappers/ModOverride/ModOverride.h"
#include "gtest/gtest.h"

TEST(Mappers_ModOverrideTests, otherModsHaveNoOverride)
{
	EXPECT_EQ("", mappers::findModOverride({}));
	EXPECT_EQ("", mappers::findModOverride({Mod("Patrum Scuta", "")}));
}

TEST(Mappers_ModOverrideTests, ck2PlusUsesCleanSlate)
{
	for (const std::string name: {"CleanSlate", "CK2Plus", "CK2Plus AIO"})
		EXPECT_EQ("CleanSlate", mappers::findModOverride({Mod(name, "")})) << name;
}

TEST(Mappers_ModOverrideTests, tianxiaComesFirst)
{
	EXPECT_EQ("Tianxia", mappers::findModOverride({Mod("Tianxia", ""), Mod("CleanSlate", "")}));
	EXPECT_EQ("Tianxia", mappers::findModOverride({Mod("CleanSlate", ""), Mod("Tianxia: Silk Road Expansion", "")}));
}
