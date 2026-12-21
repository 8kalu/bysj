package org.dromara.erp.mapper;

import org.apache.ibatis.annotations.Insert;
import org.apache.ibatis.annotations.Param;
import org.apache.ibatis.annotations.Select;
import org.apache.ibatis.annotations.Update;
import org.dromara.erp.domain.vo.PoConfirmationVo;

/** 按请求号串行化重复建单。同一事务内登记请求、写订单、保存结果。 */
public interface PoCreateRequestMapper {

    @Insert("""
        insert into erp_po_create_request (request_id, user_id, payload_hash, assistant_session_id)
        values (#{requestId}, #{userId}, #{payloadHash}, #{sessionId})
        on duplicate key update request_id = request_id
        """)
    void reserve(@Param("requestId") String requestId, @Param("userId") Long userId,
                 @Param("payloadHash") String payloadHash, @Param("sessionId") String sessionId);

    @Select("""
        select user_id as userId, payload_hash as payloadHash, order_id as orderId,
               assistant_session_id as sessionId
        from erp_po_create_request where request_id = #{requestId} for update
        """)
    RequestEntry findForUpdate(@Param("requestId") String requestId);

    @Update("update erp_po_create_request set order_id = #{orderId}, confirmed_at = now(3) where request_id = #{requestId}")
    void complete(@Param("requestId") String requestId, @Param("orderId") Long orderId);

    @Select("""
        select o.id as orderId, o.order_no as orderNo, o.exchange_rate as exchangeRate,
               o.amount_base as amountBase, r.assistant_session_id as sessionId, r.confirmed_at as confirmedAt
        from erp_po_create_request r join po_order o on o.id = r.order_id
        where r.request_id = #{requestId} and r.user_id = #{userId}
        """)
    PoConfirmationVo findConfirmation(@Param("requestId") String requestId, @Param("userId") Long userId);

    record RequestEntry(Long userId, String payloadHash, Long orderId, String sessionId) {
    }
}
