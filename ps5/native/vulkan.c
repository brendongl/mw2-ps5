/* ash links just the loader entry point; the PS5 ICD is static. */
#include <vulkan/vulkan.h>
extern PFN_vkVoidFunction vk_icdGetInstanceProcAddr(VkInstance,const char*);
VKAPI_ATTR PFN_vkVoidFunction VKAPI_CALL vkGetInstanceProcAddr(VkInstance instance,const char *name) {
    return vk_icdGetInstanceProcAddr(instance,name);
}
