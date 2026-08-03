def process_order(order):
    logging.info(f"Processing order {order.id}")
    order.status = "processed"
    return order
