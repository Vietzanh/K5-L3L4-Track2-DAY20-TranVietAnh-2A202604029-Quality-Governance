package orders_authz

import rego.v1

# Từ chối mặc định: chỉ cho phép khi mọi điều kiện đều đạt.
default allow := false

# Đọc thẳng từ input (không đặt rule tên principal/request để tránh trùng với tệp test).
# Mã lý do theo đúng thứ tự ưu tiên của PDP Python (docs/POLICY.md).
reason := "UNKNOWN_PRINCIPAL" if {
	not known_principal
} else := "ROLE_DENIED" if {
	input.principal.role != "agent"
} else := "ACTION_DENIED" if {
	input.request.action != "read"
} else := "RESOURCE_DENIED" if {
	input.request.resource != "orders_agent"
} else := "REGION_DENIED" if {
	not region_matches
} else := "ALLOW_REGION"

allow if reason == "ALLOW_REGION"

# Vùng ràng buộc lấy từ registry tin cậy, chỉ công bố khi cho phép.
region := input.principal.region if allow

known_principal if {
	is_object(input.principal)
	input.principal.principal_id == input.request.principal_id
}

region_matches if {
	is_string(input.principal.region)
	input.request.region == input.principal.region
}
